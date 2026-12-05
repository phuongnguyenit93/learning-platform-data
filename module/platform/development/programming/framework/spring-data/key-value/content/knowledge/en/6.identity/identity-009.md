# Keeping IDs Stable and Handling Key Change Requests

In Spring Data KeyValue, the ID is part of the address used to look up a record. Once an object has been saved, changing its ID can cause the application to see data at a different slot while leaving the old record behind at the previous slot. Therefore, the ID should be treated as a stable identifier throughout the object's lifecycle. If business requirements strictly demand changing a key, handle it as a controlled data migration operation.

An object's logical address consists of two components:

```text
(keyspace, id)

Example:
(products, P-100) -> Product
(customers, C-100) -> Customer
```

The keyspace identifies the data group, while the ID identifies a record within that group. The same ID value can appear in different keyspaces. However, within a single keyspace, the ID must identify exactly one storage slot according to the application's and adapter's rules.

## 1. An ID Is an Identifier, Not a Descriptive Property

An object typically has many values that can change: name, price, status, address, display code, or classification metadata. The ID plays a different role. It lets the application recognize the same object across multiple reads and updates.

For example, a product can change its name or price while still remaining product `P-100`:

| Point in Time | ID | Name | Price |
|---|---|---|---:|
| Initial | `P-100` | Mechanical keyboard | 1.290.000 |
| After update | `P-100` | Wireless mechanical keyboard | 1.590.000 |

The ID does not change because the domain object is still the same product. If you used the product name as the ID, renaming the product would simultaneously change its storage address and invalidate references pointing to the old name.

In Spring Data KeyValue, `@Id` marks the identifier property. `@KeySpace` defines the keyspace for the domain type:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String sku;
    private String name;
    private String status;

    protected Product() {
    }

    public Product(String id, String sku, String name, String status) {
        this.id = id;
        this.sku = sku;
        this.name = name;
        this.status = status;
    }

    public String getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public String getName() {
        return name;
    }

    public String getStatus() {
        return status;
    }
}
```

In this example, `id` is the storage identifier; `sku` is a product code that business rules may allow to change. When the SKU changes, the application updates the `sku` property while keeping `id` intact.

## 2. Choosing an Appropriate Identifier Type

There are two common options when designing an ID: using a stable technical identifier, or using a business code that already has uniqueness rules. Each option comes with different trade-offs.

| Strategy | Example | Suitable When | Considerations |
|---|---|---|---|
| UUID | `7d9a...` | Need to generate IDs across multiple processes or services | Hard for humans to read; requires consistent representation |
| Application-issued code | `P-10025` | Application has a centralized code-allocation mechanism | Must handle concurrent allocation and prevent duplicates |
| Source-system ID | `ERP-58291` | Records synchronized from another system | Add a namespace if multiple sources can produce colliding codes |
| Natural business key | ISBN, country code | Value is stable with clear uniqueness rules | May change due to external policies or regulations |
| Composite key | `tenant + localId` | ID is unique only within a tenant or source | Requires unambiguous encoding rules |

In distributed applications, UUIDs are often convenient because each component can generate IDs without querying a central counter. For sequential codes, you need a safe allocator when handling multiple concurrent requests or multiple instances. Do not generate IDs using `list.size() + 1`, `count() + 1`, or `hashCode()`: these approaches do not guarantee uniqueness under deletions, concurrent writes, restarts, or hash collisions.

If IDs come from multiple systems, include the source in the identifier scope or create a separate internal ID. For instance, `ERP:58291` and `CRM:58291` can come from two different source systems. When concatenating into strings, define how delimiters are escaped or use a structured encoding format so two different combinations cannot produce the same string.

## 3. Keeping the ID Stable in the Object Model

One way to reduce risk is omitting a public setter for the ID. Descriptive properties can still change through business methods, while the identifier is assigned upon object creation.

Example using a `record` to represent an immutable ID:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public record Product(
        @Id String id,
        String sku,
        String name,
        String status
) {
    public Product withName(String newName) {
        return new Product(id, sku, newName, status);
    }

    public Product withSku(String newSku) {
        return new Product(id, newSku, name, status);
    }
}
```

Java records require a Java version supporting records and a Spring Data version compatible with record mapping. If using a JavaBean, keep the `id` field private without a setter; verify that constructor mapping or field access matches your Spring Data configuration.

Not every property has to be immutable. The goal here is keeping the identifier value stable. Updating a name, price, or status should not accidentally alter the ID.

## 4. What Happens When Changing an ID After Saving?

Suppose the application already saved a product at address `(products, P-100)`. Later, code changes the ID to `P-900` and calls `save`:

```text
Before the change:
products
└── P-100 -> Product(id=P-100)

In-memory object has its ID changed:
Product(id=P-900)

After writing under the new ID:
products
├── P-100 -> Product(id=P-100)  (old record may still remain)
└── P-900 -> Product(id=P-900)  (new slot)
```

The repository receives an object with its current ID. It has no automatic knowledge of the object's prior ID before the change, so it cannot infer that the old slot should be moved or deleted. With a Map-based adapter, the write operation typically stores the value at the current keyspace and ID; the old record may remain until explicitly deleted.

Therefore, do not treat modifying the ID field and calling `save` as a rename operation. Exact behavior depends on the implementation and adapter, yet the application must actively manage the old address, the new address, and related references.

## 5. Distinguishing Business Property Changes from Identity Changes

Before fulfilling a "change code" request, identify which value the user intends to modify:

| Request | Property to Change | Does the ID Change? |
|---|---|---|
| Rename product | `name` | No |
| Update SKU under new policy | `sku` | No, if the technical ID is separated |
| Change product status | `status` | No |
| Move product to another display group | Classification property | Usually no |
| Replace identifier used by external systems | `id` or ID mapping | Possibly; requires migration |
| Move domain type to another keyspace | Keyspace in mapping | Is an address change; requires migration |

A sound model usually separates the technical ID from mutable business codes. For example, a product has ID `7d9a...` and SKU `KB-100`. If the business changes the SKU to `KB-200`, technical links still point to the same product.

If business requirements dictate that the ID itself is a mutable code, acknowledge that changing it is an identity change and design a migration workflow from the outset. Do not hide such a change inside an ordinary setter.

## 6. Controlled ID Change Workflow

When an ID genuinely must change, handle it as a migration workflow. A basic sequence includes:

1. Identify the keyspace, the old ID, and the new ID.
2. Read the old record and verify that it still exists.
3. Verify that the new ID does not already belong to another record.
4. Create the new record with the new ID and the same business data to preserve.
5. Write the new record, then read it back to verify.
6. Update references, caches, URLs, or integration messages holding the old ID.
7. Delete the old record once the transition is confirmed successful and no consumers still depend on the old ID.

Illustrative service using the `Product` record:

```java
import org.springframework.stereotype.Service;

@Service
public class ProductIdentityService {

    private final ProductRepository products;

    public ProductIdentityService(ProductRepository products) {
        this.products = products;
    }

    public Product changeId(String oldId, String newId) {
        if (oldId == null || oldId.isBlank()
                || newId == null || newId.isBlank()) {
            throw new IllegalArgumentException("IDs must not be blank");
        }

        if (oldId.equals(newId)) {
            return products.findById(oldId).orElseThrow();
        }

        Product current = products.findById(oldId).orElseThrow();

        if (products.existsById(newId)) {
            throw new IllegalStateException("The new ID is already in use");
        }

        Product replacement = new Product(
                newId,
                current.sku(),
                current.name(),
                current.status()
        );

        products.save(replacement);

        Product verified = products.findById(newId).orElseThrow();
        if (!verified.equals(replacement)) {
            throw new IllegalStateException("The new record could not be verified");
        }

        products.deleteById(oldId);
        return verified;
    }
}
```

`ProductRepository` in this example extends `KeyValueRepository<Product, String>`. The code illustrates the read, check, write, verify, and delete sequence; it assumes no competing writes during migration and that the adapter provides consistent read-after-write behavior. Checking `existsById` followed by `save` is not an atomic operation: two concurrent requests may both observe that the new ID does not exist yet. For systems with concurrent writes, use identifier-level locking, conditional inserts, or uniqueness constraints provided by the data store.

The `@Transactional` annotation only takes effect when the transaction manager and adapter in use actually support transactions for those operations. Do not add the annotation and assume writing the new record and deleting the old record are always atomic. The in-memory Map adapter does not provide durable transactional guarantees.

If the application cannot perform the entire change within a single transaction, writing the new record, verifying it, and only then deleting the old record reduces the risk of data loss. Even so, the process can halt between steps and leave two records behind. Operational procedures must be able to detect, resume, or roll back this intermediate state.

## 7. Handling an Existing New ID

Never overwrite another record simply because a user requested an ID change. Before migrating, determine what the record currently owning the new ID represents.

| Scenario | How to Handle |
|---|---|
| New ID does not exist yet | Safe to proceed with migration after verifying the old record |
| New ID belongs to another object | Reject the change or require a dedicated data-merge workflow |
| New ID already belongs to the same object from a prior run | Verify data and resume migration idempotently |
| Old ID not found | Report not found or inspect prior migration status |
| Two requests change to the same new ID | Use synchronization or conditional writes so only one request succeeds |

Do not resolve conflicts by automatically overwriting an existing record. If two records genuinely need to be merged, that is a separate business process: define which data is retained, how histories are combined, and how all references are transferred.

## 8. Updating References to the Old ID

Changing an ID can affect many components outside the repository:

- Other objects storing this record's ID as a reference.
- Caches using the ID as a cache key.
- Public URLs or bookmarks containing the ID.
- Message queues, event logs, or synchronization feeds that already emitted the old ID.
- Reports, exported files, or integrated systems storing the old ID.

Before deleting the old address, identify every place that stores or emits the ID. If all consumers cannot be updated immediately, maintain an alias table or redirect from the old ID to the new ID during a transition period.

Example alias structure:

```text
product-id-aliases
└── P-100 -> P-900

products
└── P-900 -> Product(id=P-900)
```

Aliases need an expiration policy, lookup rules, and a clear cleanup plan. Avoid creating long alias chains such as `P-100 -> P-900 -> P-950`; after each change, normalize aliases to point directly to the final target ID. Aliases must also be subject to the same access control checks as primary data.

If an ID appears in already published events, historical messages cannot be rewritten arbitrarily. Consumers must either know the old-ID mapping rules or receive a new identity event clearly linked to the previous record.

## 9. Changing Keyspaces Is Also an Address Change

The keyspace is the first component in the `(keyspace, id)` address pair. Changing `products` to `catalog-products` causes the same ID `P-100` to be looked up in a different logical region.

```text
Before:
(products, P-100) -> Product

After changing mapping:
(catalog-products, P-100) -> new slot
```

Changing the `@KeySpace` annotation does not automatically move records already written in the old keyspace. A migration similar to an ID change is required: read the old region, write the new region, verify, switch consumers, and clean up the old region only when safe. If both keyspace and ID change, record both the full source address and destination address.

## 10. Designing Re-Runnable Migrations

Data migrations can be interrupted by network errors, process crashes, or timeouts. A well-designed process must track which step completed and be safe to re-run without creating extra invalid records.

Useful principles:

- **Idempotent:** re-running the same request does not duplicate data or overwrite an unrelated object.
- **Auditable:** store the old ID, new ID, timestamp, status, and verification result of each migration attempt.
- **Resumable:** if the new record was written but the old record was not yet deleted, a subsequent run detects and completes the remaining step.
- **Reconcilable:** compare key content and record counts before deleting the source.
- **Recoverable:** know how to roll back or preserve aliases if consumers have not finished switching.
- **Protected against concurrent writes:** prevent new updates from making the destination copy stale while migration is running.

A tracking record might include the following fields:

| Field | Meaning |
|---|---|
| `migrationId` | Unique identifier for the migration request |
| `keyspace` | Data region being migrated |
| `oldId` | Source address |
| `newId` | Destination address |
| `status` | `STARTED`, `COPIED`, `VERIFIED`, `COMPLETED`, or `FAILED` |
| `updatedAt` | Timestamp of the status update |
| `error` | Error details requiring attention on failure |

These statuses are only a suggested model. The application must define valid state transitions, retry handling, and how to prevent two workers from processing the same migration concurrently.

## 11. Limitations of the Map Adapter When Changing IDs

The Map adapter is useful for learning how repositories locate objects by keyspace and ID. However, Map adapter data typically lives only in the process's memory. Consequently:

- Data may be lost when the application stops or restarts.
- There is no built-in backup copy to recover a failed migration after the process terminates.
- Multiple instances have separate memory spaces unless configured to share a storage structure.
- Do not assume checking an ID and writing a new record is atomic across multiple threads.
- Transactions, distributed locks, and durability must be evaluated against the actual production adapter or storage system.

In exercises using Map, you can simulate the ID change workflow to understand the steps and verify logic. For critical data, run migrations on an adapter with appropriate durability, backup mechanisms, synchronization, and write controls.

## 12. Testing Identity Stability and the ID Change Workflow

Tests should prove that the ID remains stable when business properties change and that migration handles edge cases properly.

Example test updating the name while preserving the ID:

```java
@Test
void changingProductNameDoesNotChangeItsIdentity() {
    Product original = new Product("P-100", "KB-100", "Keyboard", "ACTIVE");
    products.save(original);

    Product renamed = new Product(
            original.id(),
            original.sku(),
            "Wireless mechanical keyboard",
            original.status()
    );
    products.save(renamed);

    assertThat(products.findById("P-100"))
            .get()
            .extracting(Product::name)
            .isEqualTo("Wireless mechanical keyboard");
    assertThat(products.existsById("P-100")).isTrue();
}
```

For the ID change workflow, test at least the following scenarios:

| Scenario | Expected Outcome |
|---|---|
| Old ID exists, new ID does not exist | New record is written and verified; old record is cleaned up per policy |
| New ID already belongs to another object | Migration is rejected; existing data is not overwritten |
| Old ID does not exist | Returns a clear error or detects an already-completed migration |
| Old ID equals new ID | Does not create extra records or accidentally delete data |
| Failure after writing the new record | Re-running can verify and continue safely |
| Deleting the old record fails | Both addresses are recorded for reconciliation; do not report completion |
| References to the old ID exist | References are updated or aliases continue working as planned |
| Two requests target the same new ID | Only one request is allowed to complete under synchronization |

Do not check only that `findById(newId)` returns data. Verify record contents, the state of the old record, related references, and behavior when re-running the migration.

## 13. Common Mistakes

### Using a Mutable Property as the ID

When a name, email, SKU, or display code changes, the record's address changes along with it. Separate a stable technical identifier from editable business properties wherever the domain allows.

### Changing the ID and Only Calling `save`

The repository has no knowledge of the old ID when given an object already carrying a new ID. The old record may remain behind. Retain the old ID and run an explicit migration.

### Overwriting a New ID Already in Use

Check for conflicts before migrating and use conditional writes under concurrent access. Never automatically overwrite another record.

### Deleting the Old Record Before Verifying the New Record

If writing the new record fails, data can be lost. In non-transactional workflows, write and verify the new record first before deleting the source, and prepare handling for partial states.

### Forgetting References and Caches

Moving the record inside the repository is not enough if other systems still use the old ID. Inventory consumers and plan how to update them or maintain aliases.

### Assuming `@Transactional` Protects Every Adapter

Transactions only work when the transaction manager and adapter support the corresponding operations. Check the adapter's characteristics before relying on transactions to protect migrations.

## 14. Checklist When Designing IDs

- [ ] The ID represents the object's stable identity.
- [ ] The ID is annotated with `@Id` and its type matches the repository.
- [ ] The keyspace is clearly defined for the domain type.
- [ ] ID generation rules avoid collisions under concurrency and across multiple instances.
- [ ] Mutable business codes are separated from the ID where appropriate.
- [ ] Arbitrary ID changes through setters or standard update APIs are disallowed.
- [ ] If IDs must change, a migration workflow, conflict checks, and verification exist.
- [ ] References, caches, URLs, and consumers are included in the transition plan.
- [ ] There is a way to resume or recover if migration halts partway through.
- [ ] Transactions, durability, and synchronization are verified against the actual adapter.

## 15. Self-Check Exercises

1. Why are product names or SKUs usually not good choices for a stable ID?
2. Can two records in two different keyspaces share the same ID? Explain using the `(keyspace, id)` address.
3. What can happen if you change an object's ID and call `save` without deleting or migrating the old record?
4. Why is `existsById(newId)` followed by `save` unsafe under concurrent requests?
5. Why do references and caches need to be updated when an ID changes?
6. Why should changing a keyspace also be treated as a migration?
7. How should an idempotent migration handle a prior run that wrote the new record without yet deleting the old record?

**Hint:** Write out the source and destination addresses for each scenario, identify all components still referencing the source address, and describe how the system recovers if the process stops after each step.
