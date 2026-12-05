# Designing reloadable fixtures and avoiding duplicate IDs

A fixture may be loaded on first startup, when re-running tests, or after an interrupted initialization. If every load generates new logical identifiers, sample data will be duplicated. If you merely reuse IDs and call `save`, the application may unintentionally update records, hit version errors, or overwrite user-modified data.

In the **Data Initialization** chapter of **Spring Data Commons**, this lesson designs fixtures around explicit identification contracts and re-run policies. Repositories and CRUD are the tools for saving data; new-entity detection, transactions, unique constraints, derived queries, and auditing still must be checked against your active storage module.

## 1. What does reloadable mean?

Define the expected outcome before choosing a write strategy.

Given the same fixture D and data state S, one way to express idempotency is:

```text
apply(apply(S, D), D) = apply(S, D)
```

Equality must be interpreted within the scope of state the application commits to preserving. For instance, a subsequent run does not create extra products, does not alter valid business attributes, and does not repeatedly trigger a side effect required to occur once.

If every run shifts timestamps or emits external events, record counts may stay constant while the overall operation is still not idempotent.

Three requirements to separate:

| Requirement | Example |
|---|---|
| No duplicate physical identifiers | No two records share the same primary key within the store's scope |
| No duplicate business objects | No two products share the same tenant and product code |
| Reload obeys policy | Existing data is preserved, verified, or updated according to chosen rules |

A unique primary key does not solve the other two requirements if every reload uses a new ID for the same product.

## 2. Distinguishing persistence IDs and business keys

Suppose a product has:

```text
id: 1042
 tenantId: tenant-demo
 code: BOOK-SPRING
 title: Spring Data Basics
```

`id` is the persistence identifier. The pair `(tenantId, code)` can serve as the stable business key the fixture uses to recognize the same product across multiple loads.

If the next run creates record ID 1057 with the same tenant/code, primary keys differ yet business data is duplicated.

Two common strategies:

| Strategy | How the same object is recognized |
|---|---|
| Fixture uses pre-assigned IDs | IDs are deterministically defined and the module supports the matching save path |
| Persistence generates IDs | Fixture looks up by stable business key and creates only when needed |

You do not have to turn every database-generated ID into a pre-assigned ID to achieve reloadability. Persistence can generate IDs on initial creation as long as subsequent runs identify the object using another stable key.

Business keys must reflect the right scope. `code` may be unique within a tenant without being globally unique. Some stores also have partition or namespace scopes to account for.

## 3. Designing stable identifiers for fixtures

A fixture should not use per-run varying values to construct logical identifiers:

```text
A new random UUID for the same item on every load.
Current timestamp concatenated into the key of the same product.
Sequence numbers depending on position in a frequently reordered list.
```

These choices may fit creating genuinely new objects, yet they fail to re-identify the same seed item.

A string fixture ID can express a namespace:

```text
seed:demo:category:BOOKS
seed:demo:category:COURSES
```

This is a naming convention example, not mandatory Spring Data syntax. If the module uses UUID, numeric, or custom value IDs, choose a matching representation.

Useful rules:

- Base identifiers on stable source keys, not editable display names.
- Use namespaces to separate tenant/dataset scopes when needed.
- Concatenating multiple components must not produce ambiguous strings.
- Normalize keys before duplicate checks and before querying.
- Changing a business code is treated as an identity change requiring a transition plan.

Do not embed the fixture version into the ID if the same object must be updated across versions. Changing from `v1:BOOKS` to `v2:BOOKS` creates two distinct identifiers rather than updating the same category.

## 4. Normalizing keys before duplicate detection

If the system treats `book-spring`, `BOOK-SPRING`, and whitespace-padded strings as the same code, fixtures must apply that exact rule before checking.

Example input for a product seed batch:

```java
import java.util.Locale;

record SeedProduct(String code, String title) {

    SeedProduct {
        if (code == null || title == null) {
            throw new IllegalArgumentException("Fixture is missing code or title");
        }

        code = code.strip().toUpperCase(Locale.ROOT);
        title = title.strip();

        if (!code.matches("[A-Z0-9][A-Z0-9_-]{0,63}")) {
            throw new IllegalArgumentException("Invalid fixture product code");
        }
        if (title.isBlank() || title.length() > 200) {
            throw new IllegalArgumentException("Invalid fixture title");
        }
    }
}
```

This example uses a Java record and an application-chosen ASCII code rule. Length limits are not Spring Data defaults.

Normalization must align with storage policies and unique constraints. If the database uses a different collation or the application treats upper/lowercase as distinct codes, do not copy the rule above without verifying the contract.

Do not aggressively normalize legacy keys if doing so could collapse two valid existing objects onto the same key. Changing identification rules is a data change requiring deliberate handling.

## 5. Validating the whole fixture set before writing

A syntactically valid JSON/XML file can still contain two items with the same key. Multiple separate resources can also define the same item twice.

You can validate after reading and normalizing the full input set to load:

```java
import java.util.HashSet;
import java.util.List;
import java.util.Set;

final class FixtureValidation {

    static void requireUniqueCodes(List<SeedProduct> products) {
        Set<String> seen = new HashSet<>();

        for (SeedProduct product : products) {
            if (!seen.add(product.code())) {
                throw new IllegalArgumentException(
                        "Duplicate code in fixture: " + product.code());
            }
        }
    }
}
```

This example applies to a load batch belonging to **one specified tenant**. If input spans multiple tenants, the check key should be a structure containing both tenant and code rather than `code` alone.

Validate across the combined set if multiple resources participate in one batch. Two files free of internal duplicates can still collide with each other.

Pre-write checks can also include:

| Check | Goal |
|---|---|
| Required and properly typed ID/key | Avoid creating items that cannot be re-identified |
| Unique keys after normalization | Catch conflicts immediately in the source |
| Required fields and bounds | Avoid data errors mid-write |
| References exist or appear in seed set | Keep relationships valid |
| Expected dataset/version | Avoid loading the wrong data contract |

Pre-write validation reduces input errors, yet it does not replace data constraints. Database state or another process can still change after the check.

## 6. Choosing a policy for existing records

Policies should be named and stated explicitly:

| Policy | When absent | When present |
|---|---|---|
| Create if missing | Create new | Keep existing data unchanged |
| Create or verify | Create new | Compare required fields; report conflict if different |
| Update fixture-managed fields | Create new | Update only the defined set of fixture-owned fields |
| Reset isolated environment data | Per dedicated procedure | Must have an explicit reset scope |

Do not use the single word "upsert" to obscure distinct decisions. An operation named upsert in a backend may overwrite the whole document, update specific fields, or apply conditions depending on the specific API.

If a user edited a product title, the fixture must decide whether to keep that title, restore the seed title, or report a conflict. `save` does not know on its own who owns that field.

"Create or verify" is useful when seed data is a baseline contract where drift should be detected. "Create if missing" is useful when created records are expected to evolve independently afterward.

Do not wipe all data just to make a fixture easy to reload. Environment reset is a separate operation with its own scope and preconditions.

## 7. Example: create or verify by business key

Suppose `Product` has a persistence-managed ID, while `(tenantId, code)` is the business key. Illustrative repository:

```java
import java.util.Optional;
import java.util.UUID;

import org.springframework.data.repository.CrudRepository;

interface ProductRepository extends CrudRepository<Product, Long> {

    Optional<Product> findByTenantIdAndCode(UUID tenantId, String code);
}
```

This example assumes the module supports this derived query, the domain has matching mappings, and the data store enforces uniqueness on the tenant/code pair.

Application writer:

```java
import java.util.Objects;
import java.util.Optional;
import java.util.UUID;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

enum SeedOutcome {
    CREATED,
    UNCHANGED
}

@Service
class ProductFixtureWriter {

    private final ProductRepository repository;

    ProductFixtureWriter(ProductRepository repository) {
        this.repository = repository;
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public SeedOutcome createOrVerify(UUID tenantId, SeedProduct row) {
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(row);

        Optional<Product> existing = repository.findByTenantIdAndCode(
                tenantId, row.code());

        if (existing.isPresent()) {
            Product product = existing.get();
            if (!Objects.equals(product.getTitle(), row.title())) {
                throw new FixtureConflictException(
                        "Existing data differs from fixture for code " + row.code());
            }
            return SeedOutcome.UNCHANGED;
        }

        Product product = Product.create(tenantId, row.code(), row.title());
        repository.save(product);
        return SeedOutcome.CREATED;
    }
}

final class FixtureConflictException extends RuntimeException {

    FixtureConflictException(String message) {
        super(message);
    }
}
```

`Product.create(...)`, `getTitle()`, and persistence metadata belong to the application domain. The factory is assumed to produce a new entity matching how the module detects newness; it is not generated by the repository from a method name.

The example deliberately selects a separate transaction per item and needs a transaction manager supporting that propagation. The writer must be invoked through the Spring bean/proxy from another coordinator, not via self-invocation expecting the annotation to open a new transaction.

Only upon successful return from the proxied call does the coordinator record the item as complete. Constraint errors may surface at flush/commit time rather than right on the `save` line.

This code alone does not solve the race when two processes simultaneously create an absent key. The next section addresses that mandatory requirement.

## 8. Check-then-write does not prevent concurrency races

A classic scenario:

```text
Process A: look up tenant/code → not found.
Process B: look up tenant/code → not found.
Process A: create new.
Process B: also creates new.
```

Without a unique constraint on the business key, both can insert two records with different persistence IDs.

You need a store-level constraint matching the exact key scope. Depending on the module, that may be a unique constraint, unique index, conditional write, or equivalent mechanism. Mapping annotations only take effect when the actual tool/schema/index has created that constraint.

When one process loses due to a unique conflict on the guarded key, you can apply a policy:

1. Let the failing write transaction finish/roll back.
2. Identify the exact conflict type and involved constraint.
3. Re-read the object by business key in a fresh, appropriate transaction.
4. If contents satisfy the verification policy, treat it as properly created by the other process.
5. If contents differ, report a conflict instead of ignoring it.

Do not catch every integrity error and assume it means "already exists." Errors can also stem from foreign keys, required fields, other constraints, or broken mappings.

Nor should you immediately re-read inside a transaction already marked rollback-only expecting it to behave like a normal transaction. Transaction and exception handling must fit the active module/framework.

Optimistic locking on an existing record does not replace a unique constraint for two concurrent inserts when no record exists yet.

## 9. Batch-wide transaction or per-item transaction?

The two designs serve different goals:

| Design | Characteristics |
|---|---|
| One transaction for the entire batch | Can roll back everything per store capability; large batches hold resources longer |
| Per-item/per-chunk transaction | Commits incremental progress; needs recovery policy after mid-run failures |

The writer in section 7 opts for per-item transactions. If the 3rd item fails, the first two may already be committed. The next run must recognize them as `UNCHANGED` and continue processing the rest per policy.

This is a primary reason reloadable fixtures matter. Retrying serves not only normal restarts, but also unknown outcomes or interrupted batches.

If business requirements demand the entire fixture succeed or fail together, use an execution path with a transaction spanning the whole batch and drop the per-item `REQUIRES_NEW` design. Do not combine both and expect an outer transaction to roll back independent inner commits.

Across multiple data stores, do not assume one transaction annotation creates a distributed transaction. Design consistency and recovery strategies suited to the participating modules.

`saveAll` is also not proof that the whole batch is atomic or executes as a single write statement. Transaction scope, batching, and backend behavior must be verified separately.

## 10. Fixed IDs still require understanding newness and save

A fixture using pre-assigned IDs can cut down business-key lookups, yet you must understand how the module determines whether an entity is new.

Factors involved can include:

```text
Null or already-populated ID.
Null or initial version value.
Module's EntityInformation.
Persistable.isNew() if the application uses that contract.
Insert/merge/update mechanism of the repository implementation.
```

Consequently, the same object with a fixed ID does not automatically upsert as desired. It may attempt a duplicate-key insert, overwrite old data, or hit optimistic locking depending on metadata and module.

Do not try to solve this by making `isNew()` always return true. That can cause every reload to keep attempting to insert the same ID.

Nor should you copy a version from an old fixture onto an existing entity and save without understanding semantics. Version is concurrency-control metadata, not an arbitrary sample data field.

If you need repository-generated IDs to build subsequent relationships, use the return value of `save` and the module's contract. Do not assume the input object is always mutated identically across all implementations.

## 11. Relationships between items also need stable keys

A product fixture can reference a category by a stable source code:

```json
{
  "code": "BOOK-SPRING",
  "title": "Spring Data Basics",
  "categoryCode": "BOOKS"
}
```

If category IDs are persistence-generated, `categoryCode` lets the loader look up the existing category instead of hardcoding environment-specific IDs.

A sequence might be:

```text
Validate all codes and references.
    → create/verify categories.
    → look up category ID/domain by stable key.
    → create/verify products.
```

Do not assume a repository populator resolves arbitrary business keys in JSON into persistence relationships on its own. Domain mapping, aggregate boundaries, and module cascading still determine what gets saved.

If cyclic relationships or multi-step updates exist, use a dedicated import flow with valid intermediate states. Simply reordering objects in a file may not suffice.

When renaming the source code of an already-referenced item, treat it as an identity transition. Treating the new code as an entirely new item can leave the old item behind and create unintended references.

## 12. Fixture versions and scope of fixture-managed fields

Being able to reload the same version does not mean every new version should overwrite all old data.

Suppose fixture version 2 only updates a sample title, while a user added a custom description. Policy must define who owns title and description.

One way to partition ownership:

| Field kind | Policy options |
|---|---|
| Stable identifying key | Do not alter arbitrarily across runs |
| Fixture-managed fields | Update only when the fixture is permitted and the value needs changing |
| User-managed fields | Preserve during reloads |
| Audit/version metadata | Handle per framework and business policies |

You can store dataset/version or ownership info in the application's initialization state. If using checksums, define which content is hashed and which differences matter; whitespace changes in a file are not necessarily business changes.

A "completed version 2" marker should only be recorded after completion conditions are actually met. Marking upfront and failing mid-way can cause the next startup to skip missing data.

A version marker also does not replace unique constraints or concurrency guards against two instances running simultaneously. It is part of orchestration, not sole proof that actual data state is valid.

## 13. Auditing and side effects on re-run

An unnecessary `save` can trigger module callbacks, entity listeners, or auditing. Even if business properties stay unchanged, metadata or side effects may still change.

Therefore, for already-valid items under a preserve policy, the writer in section 7 returns `UNCHANGED` without calling save again.

Things to determine when seeding:

- Which system identity acts as auditor at startup.
- How creation and modification fields are handled by the framework.
- Whether events, outbox records, or external calls fire when an item is saved.
- Whether side effects need separate deduplication guards.

If a side effect occurred yet the process stopped before recording completion, the next run may execute it again. Entity re-identification alone does not ensure an email or external call happens only once.

For initialization data, specify the exact business path used. Saving straight through a repository bypasses full services, while calling a service may trigger extra behavior that fixtures must control.

## 14. Tracking outcomes and readback by key

A load-batch report can distinguish:

```text
CREATED: new item was processed successfully.
UNCHANGED: item already exists and satisfies the verification policy.
CONFLICT: item exists but violates the policy.
FAILED: did not complete due to data or infrastructure error.
```

The coordinator must record completion only after the corresponding transaction boundary succeeds. A log line before commit is not durable proof.

After the batch, verify by business keys and key attributes. Checking only `count()` easily misses problems:

| Total count looks right yet data is wrong | Example |
|---|---|
| Duplicate record plus a missing record | Total still equals expected item count |
| Data from another tenant | Verification query lacks proper scope |
| Wrong title or relationship | Counting records fails to detect it |
| Completion marker exists yet item uncommitted | Orchestration state disagrees with data |

Readback must use the exact store/module and tenant scope. In systems with read lag or specific consistency models, define matching verification conditions instead of assuming every immediate read offers the same guarantee.

Do not automatically delete items "missing from the new fixture" if the contract is merely additive or verifying. Syncing deletions is a separate policy requiring clear data-ownership boundaries.

## 15. Relationship to the built-in repository populator

A repository populator reading JSON/XML and saving domain objects works well for simple fixtures. However, the resource-reading mechanism itself does not supply all policies in this lesson.

| Need | What else must be defined |
|---|---|
| Avoid duplicate business keys | Stable keys and data constraints |
| Preserve user modifications | Field policy and existing-object handling |
| Re-run after failure | Transactions and detection of completed items |
| Multi-instance startup | Coordination and unique-conflict handling |
| Fixture versioning | Upgrade rules and completion tracking |
| Relationships by source code | Lookup/reference-resolution step |

If a fixture only needs fixed objects with simple mapping, the populator can work under the right preconditions. If you need create/verify by business key, field ownership, or conflict reporting, a reader paired with an explicit import service usually expresses the contract more clearly.

Input schemas for an import service can be application-specific DTOs; they do not need the JSON repository reader's `_class`. Conversely, do not feed a custom wrapper DTO into the populator expecting it to discover repositories for every inner element.

## 16. Scenarios to verify reloadability

| Scenario | Expected outcome under create-or-verify policy |
|---|---|
| First run on dataset lacking these keys | All valid items are created |
| Second run with the same fixture | No increase in items per key; valid items report UNCHANGED |
| Two codes differing only by case under normalization rules | Caught as duplicate during source validation |
| Duplicate key across two resources | Rejected rather than written ambiguously by arbitrary order |
| Existing data differs from verified content | Reports conflict without silently overwriting |
| Mid-batch item failure under per-item transactions | Next run recognizes committed items and processes remaining ones |
| Two instances create the same key concurrently | Data constraint blocks duplicates; conflict handled cleanly |
| Same code across two valid tenants | Not mistaken for the same object |
| Fixture version upgrade | Follows published upgrade policy |
| Item with a relationship to a category | References the right object after every run |
| UNCHANGED item | Triggers no extra save or out-of-policy side effects |
| Dataset marker reports complete | Data readback and orchestration state match |

Scenarios should verify state and content by key, not merely absence of exceptions. A run that succeeds silently while creating duplicates is still wrong.

## 17. Self-check exercises

### Scenario 1: Every startup generates a new UUID for the same category

The repository saves successfully every time with no primary-key collision.

**Analysis:** Different persistence identifiers do not prevent duplicate business objects. You need stable fixture IDs or business-key lookup before creating, along with matching data constraints.

### Scenario 2: Using existsById so assuming no race exists

Two instances both see missing data and both write.

**Analysis:** Checking and writing are two steps that can interleave. You need store-level constraints and proper conflict-handling/re-read transaction flows.

### Scenario 3: Fixed ID yet isNew always returns true

Reloading keeps trying to insert the same ID.

**Analysis:** Understand the module's new-entity detection mechanism. Stable IDs do not automatically fix a broken `Persistable` contract or newness metadata.

### Scenario 4: Bumping fixture version by changing version in every ID

Old logical objects remain while a new set of IDs gets added.

**Analysis:** Changing IDs created different objects. Version tracking for changes should be separated from the stable identifier of the object being updated/verified.

### Scenario 5: Writing the completion marker before processing items

The batch fails mid-way, yet the next startup skips it because the marker exists.

**Analysis:** Completion status does not reflect actual work. Record completion only after completion conditions are met, and plan recovery for partial runs.

### Scenario 6: Calling save on every item even when contents are unchanged

Business data looks stable, yet audit fields or events keep changing across loads.

**Analysis:** Define which effects fall within idempotency scope. If the policy is to preserve already-valid items, detect UNCHANGED and avoid unnecessary writes.

Reloadable fixtures require more than unique IDs within a file. Keep logical identifiers stable, normalize and validate sources before writing, choose an explicit policy for existing data, and rely on your module's transactions and constraints to uphold that policy across both re-runs and concurrent execution.
