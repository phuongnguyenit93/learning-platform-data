# Checking Duplicate Keys and Cross-Object References

When persisting data across multiple files, the application must enforce constraints that relational databases typically check automatically: primary keys must not collide and references between objects must point to existing targets. A file can be syntactically valid, pass checksum verification, and parse cleanly, yet the entire store is still inconsistent if two records claim the same key or one record references a non-existent ID.

Write-time validation rejects errors early. Store-wide integrity audits detect errors caused by crashes, imports, restores, bugs, or manual edits. However, checking before writing is insufficient to guarantee uniqueness when two writers run concurrently. Checking and creating the record must sit within the same transaction or exclusive lock region, and indexes and data files must be updated according to a recoverable protocol.

The Java examples use `record` and `String.strip()`, assuming Java 17 or later.

This lesson focuses on two constraint categories:

- **Uniqueness:** each logical key belongs to only one object within a defined scope.
- **Referential integrity:** every required reference points to an existing object that remains valid under lifecycle policy.

## 1. Logical Keys and Uniqueness Scope

Before checking duplicate keys, define precisely what the key is and what its uniqueness scope covers.

Suppose a system stores objects as:

~~~text
users/
  user-100.json
  user-101.json

orders/
  order-500.json
  order-501.json
~~~

Constraints might include:

- `userId` unique across the entire store.
- `email` unique among active users.
- `orderId` unique across the entire store.
- `externalId` unique only within a tenant.
- `username` case-insensitive unique within a namespace.

A key unique within one directory may still collide in another directory if the business scope is store-wide. Define the uniqueness scope before choosing how to store the index.

### Distinguishing Physical IDs from Business Keys

| Type | Example | Purpose |
|---|---|---|
| File ID | `users/100.json` | Locating the file |
| Object ID | `user-100` | Identifying the object |
| Natural key | `email` or customer code | Business-domain key |
| Composite key | `tenantId + externalId` | Scoped compound key |
| Index key | `canonicalEmail` | Value used for lookup/uniqueness checks |

Never assume the filename is the business key. A file may be renamed during migration while the object ID stays unchanged. Conversely, an ID may reside inside a file whose name differs from the ID. Indexes must state explicitly which key maps to which object ID or file path.

## 2. Canonicalize Keys Before Comparing

Two strings can differ byte-for-byte yet represent the same key in the business domain. For example, emails may be compared case-insensitively; usernames may be Unicode-normalized; external codes may have leading/trailing whitespace trimmed.

If writers normalize differently, an index can end up with two entries for what the application considers one key, or falsely reject two valid distinct values.

Define a stable canonicalization policy:

1. Check for `null` and empty strings.
2. Trim or reject whitespace per contract.
3. Normalize Unicode to the chosen form if required by the domain.
4. Apply case folding only when the key is defined as case-insensitive.
5. Use locale-independent rules; never rely on the host's default locale.
6. Enforce length and character-set limits if specified.
7. Apply the exact same function across insert, lookup, update, import, recovery, and audit.

Example:

~~~java
import java.text.Normalizer;
import java.util.Locale;
import java.util.Objects;

static String canonicalEmail(String input) {
    Objects.requireNonNull(input, "email");

    String trimmed = input.strip();
    if (trimmed.isEmpty()) {
        throw new IllegalArgumentException("email must not be empty");
    }

    String normalized = Normalizer.normalize(
        trimmed,
        Normalizer.Form.NFC
    );

    return normalized.toLowerCase(Locale.ROOT);
}
~~~

This is only an illustrative policy. Lowercasing the entire email is a system-specific business decision; do not apply this rule blindly to every identifier. Some identifiers are case-sensitive.

### Composite Keys

If `externalId` is unique only within a tenant, the index key must include the tenant:

~~~java
import java.util.Objects;

record TenantExternalKey(String tenantId, String externalId) {
    TenantExternalKey {
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(externalId);

        if (tenantId.isBlank() || externalId.isBlank()) {
            throw new IllegalArgumentException("key component must not be blank");
        }
    }
}
~~~

Do not join strings with an arbitrary delimiter if components can contain that delimiter. Use a structured `record` as the heap key or length-prefixed encoding when serializing to avoid collisions caused by ambiguous concatenation.

## 3. Unique Indexes and Check-Before-Write

A unique index maps a canonical key to an object ID:

~~~text
unique-email.index
  alice@example.test -> user-100
  bob@example.test   -> user-101
  carol@example.test -> user-102
~~~

When creating a new user:

1. Canonicalize the email.
2. Verify the unique index does not yet contain the key.
3. Create the user record.
4. Write the index entry.
5. Publish the transaction.
6. Return success only once commit satisfies the durability contract.

Performing these as separate uncoordinated steps can leave inconsistent states:

- Record written but index missing: lookup by email fails to find the user.
- Index written before record is durable: index points to a non-existent file.
- Two writers both see the key absent and both create users: duplicate key.
- Crash after writing the record before commit: orphaned record detectable by audit.

### Check-Then-Act Races

Suppose two threads simultaneously create email `X`:

~~~text
Writer A: check X -> absent
Writer B: check X -> absent
Writer A: write user-1
Writer B: write user-2
~~~

Both pass the check because checking and writing are not one atomic operation. Uniqueness requires a serialization point:

- Write lock over the index or key range.
- A single writer thread.
- Transaction manager using compare-and-set on an immutable index root.
- `FileLock` or an inter-process protocol when multiple processes write.

The lock must span uniqueness checking, object creation, index update, and commit. Locking only the index read is insufficient.

## 4. Writing Object and Unique Index as One Transaction

If the object and index live in separate files, they must share a transaction boundary. A WAL or immutable generation can be used.

An illustrative redo WAL protocol:

~~~text
BEGIN txn-700
CREATE_OBJECT user-200, file=users/user-200.json
ADD_UNIQUE email=dan@example.test -> user-200
COMMIT txn-700
force WAL

APPLY:
  write users/user-200.json
  write unique-email.index
  force files
  mark applied/checkpoint
~~~

After a crash, recovery reads commit records and redoes committed changes. If a transaction did not commit, do not admit its index entry into current state. For derived indexes built from data files, recovery can rebuild the index after verifying the object set.

### Pseudocode

~~~text
createUser(input):
    key = canonicalize(input.email)

    acquire uniqueness lock(key)
    acquire transaction/WAL lock

    if uniqueIndex contains key:
        release locks
        reject duplicate

    objectId = allocate object id
    changes = [
        create user object,
        add key -> objectId to unique index
    ]

    append BEGIN and UPDATE records
    append COMMIT
    force WAL

    apply changes idempotently
    force data and index
    publish consistent version

    release locks
    return objectId
~~~

In real implementations, establish a deterministic lock ordering to avoid deadlocks when a transaction touches multiple unique keys. One approach is sorting keys by canonical byte order and acquiring locks in that order.

### CAS with an Immutable Index Root

If the index resides in an `AtomicReference` pointing to an immutable map, CAS can publish a new version. However, CAS protects only the in-JVM root. It does not make index and object file persistence atomic together, nor does it coordinate separate processes. A WAL or generation manifest is still required to keep on-disk state consistent.

## 5. Checking Cross-Object References

A record may hold a foreign key or a list of IDs referencing other objects:

~~~json
{
  "orderId": "order-500",
  "customerId": "customer-42",
  "itemIds": ["item-1", "item-2"]
}
~~~

Constraints might include:

- `customerId` must point to an existing customer.
- Each `itemId` must point to a valid item.
- A payment must reference an existing order.
- A child object must reference a parent in the same tenant.
- The relationship may require the target object to be active, not merely present on disk.

Clearly define reference semantics:

| Reference Type | Rule |
|---|---|
| Required reference | Must not be null and target must exist |
| Optional reference | May be null; if present, target must exist |
| Weak reference | May point to a deleted object; caller handles missing targets |
| Tenant-scoped reference | Target must belong to the same tenant |
| Versioned reference | Target must have a compatible version/generation |
| Historical reference | May point to a tombstoned object or historical archive |

Not every ID in a payload is a foreign key. A string retained purely for display or audit tracing does not necessarily require the target to still exist. Constraints must follow the domain model.

## 6. Dangling References and Orphan Objects

There are two symmetric errors:

- **Dangling reference:** object A references B, yet B does not exist or is invalid.
- **Orphan object:** object B exists without any object referencing it, while the domain requires B to have a parent/reference.

Example:

~~~text
orders/order-500.json:
  customerId = customer-42

customers/:
  customer-42.json does not exist

=> dangling reference
~~~

An orphan is not always an error. A user with no orders yet can be completely valid. A file not referenced by an index might be a leftover temp file from a crash or an object accessed by a different ID. Flag an orphan only when domain rules require an owner/parent.

### Detecting Dangling References

For each source object:

1. Parse the record and verify its schema.
2. Read fields defined as references.
3. Canonicalize target IDs under the same policy.
4. Look up targets in the object index or catalog.
5. Verify target existence, active status, and matching scope as required.
6. Log violations with source ID, field, target ID, and violation type.

Do not check only whether a file path exists. A file can exist yet hold a different object ID, a different tenant, or an incompatible version. Verify the identity inside the record.

### Directional Referential Integrity

Parent-child relationships are usually directional:

~~~text
Customer
   |
   +---- Order
            |
            +---- OrderItem
                      |
                      +---- Product
~~~

When deleting a `Customer`, the system must decide:

- `RESTRICT`: reject if any `Order` still references it.
- `CASCADE`: delete or tombstone dependent `Order` records within the same transaction.
- `SET_NULL`: set references to `null` if the schema allows.
- `SOFT_DELETE`: mark customer deleted while retaining the object so historical references stay valid.

Do not pick a single default policy for every relationship. For example, historical orders normally preserve customer identity for auditing even after a customer closes their account.

## 7. Ordering Creation and Deletion of Referenced Objects

When creating a child object requiring an existing parent, checking parent existence and writing the child must be protected by the same transaction or lock. If the parent can be deleted concurrently, checking existence before writing the child without locking introduces a race:

~~~text
Writer A: check customer-42 exists
Writer B: delete customer-42 and commit
Writer A: create order referencing customer-42 and commit
~~~

The result is an order with a dangling reference even though Writer A's parent check passed.

One of these approaches is required:

- Acquire a shared lock on the parent while creating the child; deletion requires an exclusive lock.
- Use a transaction manager serializing child creation and parent deletion.
- Use immutable generations and CAS on a root covering both parent and child indexes.
- Use version checks so commit succeeds only if the parent remains at the checked version.

### Deletion Rules by Relationship

| Policy | On Parent Deletion | Use When |
|---|---|---|
| `RESTRICT` | Reject if children still exist | Children require a living parent |
| `CASCADE` | Delete/tombstone children in the same transaction | Children have no independent meaning |
| `SET_NULL` | Set child references to null | Reference is optional |
| `SOFT_DELETE` | Keep object, mark inactive/deleted | History or audit trails are required |
| `DETACH` | Clear link while keeping child | Child can exist independently after detachment |

When cascading across multiple levels, specify ordering and object-count limits. A transaction deleting millions of children may be too large to hold all mutations in RAM or a single WAL record. A multi-step job with a `deleting` state can be used, provided readers and writers understand the intermediate state; never expose the parent as fully deleted before required invariants hold.

### Updating Business Keys

When changing an email from `X` to `Y`, do not remove `X` from the index before checking `Y`. The transaction needs to:

1. Canonicalize `X` and `Y`.
2. Lock both keys in a deterministic order.
3. Verify `Y` does not belong to another object.
4. Write the updated object with `Y`.
5. Remove the mapping for `X` and add the mapping for `Y` within the same transaction.
6. Commit WAL and publish the new version.
7. On failure, recovery must keep both object and index at the same version.

## 8. Store-Wide Audits for Duplicate Keys and Broken References

Write-time checks do not catch pre-existing errors. An integrity audit reads a consistent snapshot, scans objects and indexes, and produces a violation report.

The audit should distinguish categories:

- Duplicate object IDs.
- Duplicate canonical business keys.
- Index entries pointing to non-existent objects.
- Objects missing mandatory index entries.
- Dangling required references.
- Cross-tenant or wrong-object-type references.
- Orphan children when domain rules require a parent.
- Parseable objects with unsupported schema/versions.
- Files unmanaged by the manifest or catalog.

Audits must run on a fixed snapshot. Scanning while writers modify data and indexes can cause false positives by reading objects from a new version alongside indexes from an old version. Pin an immutable generation, acquire read locks, or use a checkpoint snapshot before scanning.

### Java: Detecting Duplicate Keys

The following example assumes the audit has already read objects from a snapshot, each with an ID and email. It uses `putIfAbsent` to retain the first owner and record subsequent duplicates.

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

record UserRecord(String userId, String email) {}

record DuplicateKey(
    String canonicalKey,
    String firstUserId,
    String duplicateUserId
) {}

static List<DuplicateKey> findDuplicateEmails(
        Iterable<UserRecord> users) {

    Map<String, String> ownerByEmail = new HashMap<>();
    List<DuplicateKey> duplicates = new ArrayList<>();

    for (UserRecord user : users) {
        String key = canonicalEmail(user.email());

        String existingOwner = ownerByEmail.putIfAbsent(
            key,
            user.userId()
        );

        if (existingOwner != null) {
            duplicates.add(new DuplicateKey(
                key,
                existingOwner,
                user.userId()
            ));
        }
    }

    return List.copyOf(duplicates);
}
~~~

If a key appears three times, this reports the second and third occurrences against the first owner. Reports should retain the full list of object IDs so operators can inspect every copy rather than arbitrarily picking one record as canonical.

Never auto-delete duplicates during an audit. Choosing the canonical object may require examining creation time, sequence, business status, incoming references from other objects, and transaction history.

### Java: Detecting Dangling References

Simple example for orders and customers:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Set;

record OrderRecord(String orderId, String customerId) {}

record DanglingReference(
    String sourceId,
    String field,
    String targetId
) {}

static List<DanglingReference> findDanglingOrders(
        Iterable<OrderRecord> orders,
        Set<String> existingCustomerIds) {

    List<DanglingReference> violations = new ArrayList<>();

    for (OrderRecord order : orders) {
        String customerId = order.customerId();

        if (customerId == null
                || !existingCustomerIds.contains(customerId)) {
            violations.add(new DanglingReference(
                order.orderId(),
                "customerId",
                customerId
            ));
        }
    }

    return List.copyOf(violations);
}
~~~

In production code, `existingCustomerIds` must contain verified IDs from the snapshot within the matching tenant/scope. If references are permitted to point to soft-deleted customers, the audit must apply the domain's exact policy instead of plain set membership.

## 9. Bidirectional Index Auditing

If an index is derived from object files, verify both directions:

1. Every indexable object has a corresponding index entry.
2. Every index entry points to an existing object with a matching key.

Example:

~~~text
users/user-100.json:
  userId = user-100
  email = alice@example.test

unique-email.index:
  alice@example.test -> user-100
  ghost@example.test -> user-999
~~~

The audit detects:

- `alice@example.test` is valid.
- `user-100` must have exactly one entry for its canonical email.
- `ghost@example.test` points to non-existent `user-999`.
- If `user-100` holds a different email than the index key, the entry is stale.
- If two objects share the same canonical email, uniqueness is violated.

An entry pointing to an existing object can still be wrong if that object no longer owns that key. Compare the canonical value inside the object with the index key rather than checking only file existence.

### Is the Index a Source of Truth or Derived Data?

There are two models:

| Model | Rules |
|---|---|
| Index as source of truth | The index requires WAL, checksums, versioning, and recovery like primary data |
| Index as derived data | Rebuildable from verified object records; requires manifest/versioning to confirm generation alignment |

Do not mix the two models. If the index is rebuildable, define the rebuild procedure explicitly and never rely on a corrupted index to decide which objects to delete. If the index is primary data, losing the index may mean losing uniqueness enforcement and requires restoring from backup/WAL.

## 10. Auditing Datasets Larger Than RAM

A `HashMap` holding every key can consume more memory than serialized data. For hundreds of millions of objects, audits must be designed with bounded memory.

Options:

- Partition data by tenant or key range and audit one partition at a time.
- Use sorted runs on disk: emit `(canonicalKey, objectId)` pairs, sort each batch, then merge to detect adjacent duplicate keys.
- Use external sort if the entire key set exceeds RAM.
- Use existing indexes to identify candidates while still verifying source records.
- Use Bloom filters for fast pre-filtering in certain cases; false positives must still be verified with an exact structure.

A Bloom filter cannot prove uniqueness because it has false positives and does not identify which object owns a key. It only cuts down certain lookups; duplicate conclusions must rest on an exact index or sorted key comparison.

### External Sort for Duplicate Audits

A possible workflow:

1. Scan the snapshot and emit `canonicalKey, objectId` into size-bounded batches.
2. Sort each batch by `canonicalKey` and write a temporary run.
3. K-way merge runs in key order.
4. Whenever the current key equals the previous key, record a duplicate report entry.
5. Force and close the report.
6. Verify the report is complete, then publish.
7. Delete temporary runs after the audit finishes.

This keeps RAM usage near batch and merge buffer limits at the cost of temporary disk I/O. Temporary runs must live in a dedicated audit workspace, never treated as primary data files.

## 11. Post-Audit Fixes: Controlled Repair

Audits should produce an immutable report containing:

- Audit ID and inspected snapshot/generation.
- Store ID and schema version.
- Start/end timestamps.
- Count of scanned objects.
- Counts of duplicate keys and dangling references.
- List of source ID, field, target ID, and violation type.
- Checksum of the report itself.

Repair must be a separate operation. Never delete or edit objects merely because an audit detected a violation.

### Repair Workflow

1. Run an audit on a fixed snapshot.
2. Verify each violation against source data and logs.
3. Identify the canonical object or business policy.
4. Inspect other objects referencing the objects to be modified or deleted.
5. Generate a versioned repair plan listing exact changes.
6. Apply the plan via transaction/WAL or a new generation.
7. Force data and indexes.
8. Re-run the audit on the new generation.
9. Publish the generation only if mandatory invariants pass.
10. Retain the pre-repair snapshot for rollback/investigation per retention policy.

### Repair Strategies

| Violation | Possible Resolution |
|---|---|
| Duplicate natural key | Identify rightful owner; rename key, merge, or quarantine duplicate |
| Index missing entry | Rebuild entry if object record is authoritative |
| Index pointing to non-existent object | Verify WAL/manifest; remove orphaned entry via transaction |
| Dangling required reference | Restore target, fix source, or quarantine record |
| Cross-tenant reference | Reject or fix per verified ownership |
| Orphan child | Attach rightful parent, transition to independent status, or quarantine |
| File checksum corruption | Restore from backup/replica; never edit payload by guesswork |

When valid data cannot be determined, preserve evidence and quarantine the record. Automated repair lacking sufficient context can turn a detectable error into irreversible data loss.

## 12. Enforcing Constraints During Recovery and Import

Recovery and import are two paths that can introduce many objects into a store without going through single-object creation APIs. They must obey the exact same canonicalization and integrity rules.

### Recovery

- Select valid snapshot and WAL chains first.
- Replay transactions up to commit markers.
- Do not run audits mid-replay while transactions are partially applied.
- After reconstructing the generation, verify unique indexes and reference invariants.
- If new duplicates or dangling references appear after replay, halt publication and preserve WAL/snapshot for investigation.
- Never drop committed transactions just to make an audit pass if doing so breaks log order.

### Import / Bulk Load

Bulk imports should run a validation phase before commit:

1. Parse and schema-validate all records.
2. Canonicalize keys and check intra-batch duplicates.
3. Check duplicates against existing store data.
4. Check intra-batch references.
5. Check references against existing store data.
6. Build import manifest and transaction log.
7. Commit data and indexes together in one generation.
8. Run a fast post-publish audit or full audit per policy.

If an import contains objects referencing other objects within the same batch, validate the batch as a whole. Do not reject a record solely because its target appears on a later line; conversely, do not commit a record if its target ultimately exists in neither the batch nor the store.

## 13. Testing Uniqueness and Referential Integrity

Tests should cover normal writes, concurrency, crashes, and audits:

| Scenario | Expected Outcome |
|---|---|
| Create two objects with same canonical key | Second transaction rejected |
| Two writers concurrently create same key | Only one writer commits |
| Two Unicode strings equivalent per policy | Treated as the same canonical key |
| Same key in two different tenants | Permitted when scope is tenant-local |
| Create child with existing parent | Commit succeeds |
| Parent deleted concurrently during child creation | Lock/version conflict prevents dangling reference |
| Delete parent under `RESTRICT` while child exists | Transaction rejected |
| Delete parent under `CASCADE` | Children handled in transaction or stateful multi-step protocol |
| Crash after object write before index apply | Recovery completes or rolls back consistently |
| Index entry pointing to non-existent file | Audit detects dangling index |
| Object exists without index entry | Audit detects missing index |
| Two objects sharing natural key after import | Audit reports duplicate without auto-picking winner |
| Reference pointing to wrong tenant | Audit reports scope violation |
| Audit running while writers update | Audit uses fixed snapshot, avoiding false positives |

### Basic Uniqueness Test

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

import java.util.HashMap;
import java.util.Map;

import org.junit.jupiter.api.Test;

class UniqueKeyTest {
    @Test
    void rejectsSecondOwnerForSameCanonicalKey() {
        Map<String, String> ownerByKey = new HashMap<>();

        assertNull(
            ownerByKey.putIfAbsent("alice@example.test", "user-1")
        );

        String existing = ownerByKey.putIfAbsent(
            "alice@example.test",
            "user-2"
        );

        assertEquals("user-1", existing);
    }
}
~~~

This test verifies `putIfAbsent` semantics in a single-threaded map. Testing concurrency requires multiple threads invoking the transaction manager concurrently and verifying only one commits. If multiple processes can open the store, integration tests across separate processes are needed to verify inter-process locking.

### Reference Tests

Build fixtures with customers and orders, then verify:

- Orders referencing an existing customer succeed.
- Orders referencing a non-existent customer are rejected.
- Customers in a different tenant are rejected when references are tenant-scoped.
- Soft-deleted customers follow the defined domain policy.

## 14. Design Rules for Long-Term Invariants

Uniqueness and referential integrity are not one-time import checks. They are invariants that must hold across every write path: APIs, batch imports, recovery, compaction, migration, restore, and repair.

A design can formalize a responsibility matrix:

| Operation | Unique Key | Reference |
|---|---|---|
| Create object | Check and reserve key inside transaction | Verify target exists and matches scope |
| Update key | Lock old/new keys, check collision | Verify altered references |
| Delete object | Remove unique mapping in same transaction | `RESTRICT`/`CASCADE`/`SET_NULL`/`SOFT_DELETE` |
| Import | Check batch and current store | Check intra-batch and store references |
| Recovery | Replay committed records and rebuild index if needed | Verify invariants before publishing |
| Compaction | Retain one owner per key per version policy | Never drop targets still referenced |
| Restore backup | Verify uniqueness after restore | Verify references and consistent generation |
| Repair | Apply controlled plan | Review every affected source object |

### Comparators and Canonicalization Must Be Versioned

If key canonicalization rules change—for example, from case-sensitive to case-insensitive—two previously distinct keys can collide. Manifests/indexes should record the canonicalization policy or schema version.

Migrations should:

1. Read the old snapshot using the old policy.
2. Compute canonical keys under the new policy.
3. Detect collisions before publication.
4. Decide merge/rename/quarantine per business rules.
5. Build the new unique index.
6. Publish the new generation after the audit passes.

Never change the canonicalization function in a deployment and keep using the old index without rebuilding it.

### Key-Level Locking and Lock Ordering

If a transaction modifies multiple unique keys, always acquire locks in a deterministic order, such as ascending canonical-key byte order. This reduces deadlock risk between two transactions locking the same keys in reverse order.

In-JVM locks coordinate threads only within one process. If multiple processes can write to the store, a single writer process, `FileLock`, or an inter-process protocol is required. Regardless of the locking mechanism, validation and commit must stay within the same protected boundary.

## 15. Common Design Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Checking duplicates only before writing | Two writers can both pass the check | Use locks or atomic transactions |
| Using filename as natural key without rules | Renames or imports create logical duplicates | Separate object ID, file ID, and business key |
| Different canonicalization between insert and lookup | One key can have multiple representations | Share one versioned policy |
| Lowercasing with default locale | Results vary across environments | Use locale-independent rules |
| Joining composite keys with unescaped delimiters | Two component tuples produce the same string | Use structured keys or length-prefixed encoding |
| Checking only target file existence | File may hold another object ID or tenant | Verify identity and scope inside the record |
| Deleting parent without handling children | Dangling references | Apply `RESTRICT`/`CASCADE`/`SET_NULL`/`SOFT_DELETE` |
| Treating every orphan as an error | Falsely deleting valid objects without parents | Define explicit domain invariants |
| Writing object and index separately | Missing index or index pointing to uncommitted object | Use WAL or immutable generations |
| Using Bloom filter to conclude duplicates | False positives trigger false rejections | Verify via exact index |
| Auditing while data mutates | False errors across mixed versions | Audit over a consistent snapshot |
| Auto-deleting duplicates during audit | Can lose referenced objects | Build a repair plan and preserve evidence |
| Skipping reference checks during recovery/import | Store recovers files with broken relationships | Audit invariants before publishing |
| Changing canonicalization without rebuilding index | Hidden duplicates or broken lookups | Migrate and audit by policy version |

## 16. Checklist for an Integrity Audit

Before running an audit:

- Choose a fixed snapshot/generation and record its ID.
- Verify manifest, checksums, and schema version.
- Define uniqueness scope and canonicalization version.
- Identify required, optional, weak, and tenant-scoped references.
- Guarantee the snapshot does not change during the audit.

During the audit:

- Parse each object and verify its internal object ID.
- Compute canonical keys with the writer's exact policy.
- Detect duplicate keys and record all owners.
- Compare objects against unique indexes bidirectionally.
- Verify every reference and target scope.
- Distinguish dangling references from valid orphans.
- Never modify source data while auditing.
- Record progress, counts, and errors per partition so work can resume.

After the audit:

- Force and publish the completed report.
- Mark severity and violation types clearly.
- Generate a separate, reviewable repair plan.
- Apply repairs via transaction or new generation.
- Re-run the audit on the new generation.
- Retain the pre-repair snapshot per retention policy.

## 17. Key Principles to Remember

- Logical keys need an explicit uniqueness scope: store-wide, tenant, or namespace.
- Distinguish file ID, object ID, natural key, and index key.
- Canonicalize keys identically across insert, lookup, import, recovery, and audit.
- Check-before-write is insufficient; uniqueness requires transactions or locks.
- Write objects and indexes within the same transaction boundary.
- Reference checks must verify target identity, status, and scope.
- A dangling reference is a source pointing to an invalid target; an orphan is an error only when the domain requires a parent.
- Deleting a parent requires a `RESTRICT`, `CASCADE`, `SET_NULL`, or `SOFT_DELETE` policy.
- Audits run on fixed snapshots to avoid mixing multiple generations.
- Verify indexes bidirectionally: objects missing entries and entries pointing to wrong objects.
- Bloom filters aid filtering but never replace exact verification.
- For datasets larger than RAM, use partitioning or external sort.
- Repairs require a plan, transactions, re-auditing, and preserved evidence.
- Recovery, import, compaction, and restore must all uphold the same invariants.

## Self-Check Exercises

1. Why must uniqueness scope be defined before building an index?
2. How do file ID, object ID, and natural key differ?
3. What problem does canonicalization solve when comparing keys?
4. Why must `Locale.ROOT` or locale-independent rules be used during normalization?
5. How does a check-then-act race happen when two writers create the same key?
6. Why must object files and unique indexes share the same transaction boundary?
7. How does referential integrity differ from merely checking whether the target file exists?
8. How do dangling references and orphan objects differ?
9. When should `RESTRICT`, `CASCADE`, `SET_NULL`, or `SOFT_DELETE` be used?
10. Why must parent existence checks be protected against concurrent deletion?
11. Which two directions must an index audit verify?
12. Why cannot a Bloom filter prove uniqueness?
13. When data exceeds RAM, how does external sort assist auditing?
14. Why should audits run on immutable snapshots?
15. Why should duplicates not be auto-deleted or dangling references auto-fixed without a repair plan?
16. Which write paths outside normal APIs must enforce the same integrity rules?

A file store is truly consistent only when objects, unique indexes, and their references collectively describe a valid state. Build invariants into the transaction write path, re-verify via snapshot audits, and repair only after determining the business-accurate truth.
