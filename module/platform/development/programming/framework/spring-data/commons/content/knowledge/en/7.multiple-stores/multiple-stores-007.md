# Evaluating API Portability When Switching Stores

Spring Data Commons allows multiple modules to share contracts such as `Repository`, CRUD, pagination, sorting, projections, Query by Example, and auditing. As a result, when switching stores, part of your knowledge and API shape can be reused.

However, **preserving method signatures does not mean preserving all behavior**. Two repositories that both have `save`, both return `Page`, or both use the same derived query name can still differ in mapping, concurrency control, transactions, query cost, and resulting errors.

This lesson belongs to the **Multiple Stores** chapter of the **SPRING_DATA_COMMONS** module. The goal is to evaluate which parts can be carried over to a new store, which parts need an adapter, and which parts must be redesigned or re-verified.

## 1. Portability Must Be Evaluated at Multiple Levels

Do not conclude an API is "portable" merely because the code still compiles after changing dependencies.

| Evaluation level | Question to answer |
| --- | --- |
| API shape | Are method names, parameters, and return types still usable? |
| Data representation | How are IDs, numbers, timestamps, enums, nulls, and related structures stored? |
| Semantics | Do identical inputs produce equivalent results and state changes? |
| Consistency | Do transactions and concurrent update controls meet previous requirements? |
| Operational characteristics | Do queries have acceptable cost, latency, and error handling? |

A change can preserve the API at the first level while breaking requirements at the third or fourth level.

For example, the application still calls `findById`, yet IDs are converted to another representation; or it still calls `save`, yet a sequence of operations is no longer covered by a transaction as before.

Therefore, portability must be tied to **a specific set of requirements**, not treated as an absolute property of interface names.

## 2. Commons Unifies Contracts; Modules Govern Execution

You can picture this as:

```mermaid
flowchart TD
    A["Application needs and contracts"]
    B["Shared Spring Data Commons API"]
    C["JPA-based implementation"]
    D["MongoDB-based implementation"]
    E["Relational model, provider, and database"]
    F["Document model, client, and database"]

    A --> B
    B --> C
    B --> D
    C --> E
    D --> F
```

Implementations sharing the same foundation are not forced to use the same execution plan.

For example:

- The CRUD contract does not require every store to manage objects via a JPA persistence context.
- `Pageable` describes a page request; it does not guarantee identical offset costs.
- `Sort` describes the desired order; it does not automatically unify collation.
- Auditing has a shared abstraction, yet requires integration with each respective persistence lifecycle.

When switching stores, keep the requirements that matter to the application and evaluate how the new store satisfies them. Do not force the new store to emulate every internal detail of the old store if the application does not need that detail.

## 3. Inventory APIs Before Swapping Dependencies

Before evaluating, you need to know which capabilities the application actually uses.

| Group | Examples to record |
| --- | --- |
| Basic CRUD | `save`, `saveAll`, `findById`, `delete`, `deleteById` |
| Queries | Derived queries, declared queries, custom fragments |
| Results | `Optional`, `List`, `Page`, `Slice`, projections |
| Mapping | ID types, versions, relationships, nested objects, converters |
| Transactions | Which use cases require multiple changes to succeed or fail together? |
| Integration | Auditing, callbacks, domain events, exception translation |
| Operations | Indexes, data volume, page size, and target latency |

Look especially for dependencies hidden inside implementations:

- A service relying on mutating an entity and letting it auto-flush without an explicit save call.
- A fragment using one module's `EntityManager` or template.
- A query using store-specific syntax.
- A mapper dropping ID or version information.
- Error handling depending specifically on exceptions from the old driver.

This inventory bounds what must be tested. There is no need to evaluate every Spring Data capability if the application uses only a small subset.

## 4. Assessing Reusability Across Abstraction Groups

| API or mechanism | Reusable part | Part needing re-evaluation |
| --- | --- | --- |
| `Repository<T, ID>` | Contract model and type metadata | Managing store, mapping of `T`, meaning of `ID` |
| `CrudRepository` | Shared operation names and contracts | New-entity detection, updates, deletes, versioning, and transactions |
| `ListCrudRepository` | `List`-based collection result contract | Ordering, data bounds, and fetch cost |
| Derived queries | Naming conventions and many simple conditions | Supported keywords, property paths, and execution |
| `Pageable`, `Sort` | Request-describing types | Collation, null ordering, indexes, and pagination cost |
| `Page`, `Slice` | Result contract shape | Count cost, consistency, and how next pages are determined |
| Projections | Some read contracts and DTOs | Mapping, field extraction, optimization, and nested relationships |
| QBE | `Example`, `ExampleMatcher`, and example-matching intent | Comparisons, nulls, default values, and store capabilities |
| Auditing | Timestamp/auditor semantics and shared abstractions | Enabling configuration, callbacks, identity source, and write paths |
| Custom fragments | Behavior interface if semantics remain valid | Technology-specific implementation |

"Reusable" does not mean "no testing needed." It indicates where opportunities exist to keep contracts or code organization.

Conversely, an implementation using JPQL does not automatically become a MongoDB query just by sitting behind a shared interface.

## 5. Example: Same Repository Shape, Different Persistence Models

Suppose an application has product properties:

| Property | Meaning |
| --- | --- |
| `id` | Application-assigned product code, `String` in this example |
| `name` | Display name |
| `category` | Category code |
| `price` | Price of type `BigDecimal` |
| `active` | Active-for-sale status |

There can be two separate persistence models:

- `ProductEntity` mapped for JPA.
- `ProductDocument` mapped for MongoDB.

The JPA repository uses Commons contracts:

```java
import java.math.BigDecimal;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.repository.CrudRepository;

public interface JpaProductRepository
        extends CrudRepository<ProductEntity, String> {

    Page<ProductEntity>
        findByActiveTrueAndCategoryAndPriceLessThanEqual(
            String category,
            BigDecimal maxPrice,
            Pageable pageable
        );
}
```

The MongoDB repository has a similar shape:

```java
import java.math.BigDecimal;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.repository.CrudRepository;

public interface MongoProductRepository
        extends CrudRepository<ProductDocument, String> {

    Page<ProductDocument>
        findByActiveTrueAndCategoryAndPriceLessThanEqual(
            String category,
            BigDecimal maxPrice,
            Pageable pageable
        );
}
```

These snippets assume the models already have mappings, corresponding properties, and appropriate infrastructure configured for each module. Interface names help humans distinguish them; the actual store is determined by metadata and configuration.

Both repositories preserve many elements:

- Both use the CRUD contract.
- Both express status, category, and price ceiling conditions.
- Both accept pagination requests.
- Both return results under the `Page` contract.

However, they do not have the exact same Java types because `ProductEntity` and `ProductDocument` differ. They also do not yet prove that data is compared, updated, or concurrency-controlled identically.

### No Need to Force One Class to Carry Every Annotation

Separating persistence models gives each store an unambiguous mapping. The application can share a business type or DTO, then convert at the adapter.

Do not add annotations from multiple stores onto the same class just to keep the generic `T` unchanged if doing so makes mapping and repository classification ambiguous.

## 6. Mappings Can Alter the Meaning of an Identical API

### 6.1. IDs and New-Object Detection

Keeping the same `String` type is not enough to prove identical storage representation or identical ID conversion rules.

You must determine:

- Who generates the ID: the application or the data store?
- Does the ID need a converter?
- Does the store convert certain values to another internal type?
- Are new objects detected by ID, version, or another mechanism?
- Are legacy IDs preserved when migrating data to the new store?

For instance, a numeric ID generator in a relational database does not automatically appear in MongoDB just because the repository still uses `Long`.

If you use a stable business ID to reduce coupling, you must still guarantee mapping and uniqueness of that ID.

### 6.2. Monetary Amounts and Range Comparisons

The `PriceLessThanEqual` condition only matches intent when `price` is stored and compared with proper numeric semantics.

Inspect precision, scale, and converters. A Java `BigDecimal` value can be represented differently depending on mapping; never let string comparison unintentionally replace numeric comparison.

Do not check only whether data can be read back. Test range filtering, sorting, and boundary values as well.

### 6.3. Timestamps and Enums

Check timestamp precision, time-zone representation, and conversion rules. Two Java values that read back "almost the same" can still affect ordering or time predicates.

For enums, storing by name or ordinal is a mapping decision. Switching stores requires reviewing existing data and value-evolution strategies.

### 6.4. Nulls, Missing Fields, and Default Values

In document models, an absent field and a field with a `null` value can have different query semantics. A relational model has a different representation.

Additionally, primitive types like `boolean` have default values. When constructing a QBE probe or mapping data, `false` may enter a condition even when the caller did not intentionally select it.

### 6.5. Relationships Do Not Automatically Turn Into Nested Documents

Entity relationships, joins, and cascades in JPA are not equivalent by default to nested documents or references in MongoDB.

A derived query with the same property path may need a different data structure, incur different costs, or not be supported in the same way.

That is a data model change, not just an import change.

## 7. Generic CRUD Still Requires Semantic Verification

### save and saveAll

Do not treat `save` as an insert/update statement with fixed semantics across every store.

JPA has a persistence context and dirty checking. Another store does not necessarily track object mutations that way. Services that rely on mutating an entity and letting it be written automatically may need changes when switching stores.

Always use the returned saved result when state produced by saving is needed. Also verify new-object detection and version metadata.

`saveAll` likewise does not guarantee identical batching or atomicity across stores.

### findById and existsById

Check ID conversion and not-found behavior. `existsById` returning true at one moment does not lock state for the next action.

Switching stores can change read consistency or read preferences. Existence-check contracts do not solve concurrent read-then-write races on their own.

### delete and Bulk Delete Methods

Distinguish deleting by entity from deleting by ID, versioning, callbacks, cascades, and referential constraints.

A relational database may reject a delete due to a constraint that the new store does not provide automatically. If that constraint is a business requirement, preserve it with an appropriate mechanism rather than ignoring it just because the delete call runs.

If the system uses soft deletes or change history, evaluate their implementations separately. Generic CRUD APIs do not automatically transfer those policies to the new store.

## 8. Derived Queries, Projections, and QBE: Keep Intent, Verify Capabilities

### 8.1. Derived Queries

Simple conditions can be easy to reuse, yet there is no mandatory keyword set supported identically by every store.

Specialized keywords such as regex or geospatial matching must be verified separately. A method name compiling does not prove the query can be initialized and executed.

When there are multiple condition branches or complex property paths, check both semantics and how the new store processes them.

### 8.2. Declared Queries and Fragments

Annotations sharing the short name `@Query` can belong to different packages and query languages.

A fragment using `EntityManager` or an old store's template API usually needs a new implementation. The fragment contract can be kept if its business meaning still fits.

Do not merely swap the annotation import and assume the old query text is valid in the new technology.

### 8.3. Projections

DTOs or some interface projections can be reused. However, check:

- Property names and mapping rules.
- Nested data.
- Nulls and type conversions.
- The set of fields actually fetched.
- Data loading cost.

Projections do not guarantee that both stores fetch only a small subset of fields. Nor should you use a partial projection read to overwrite an aggregate as if it were complete.

### 8.4. Query by Example

Keeping `ExampleMatcher` does not mean every string comparison, null handling, and default value behaves identically.

Turn search requirements into concrete test cases, then test each case on the new store. When QBE cannot express a requirement, choose another suitable query mechanism rather than silently weakening the requirement.

## 9. Pagination and Sorting Have Both Functional Requirements and Cost

With the same `PageRequest`, check:

| Aspect | Question |
| --- | --- |
| Ordering | Is there an explicit sort and a secondary key breaking ties deterministically? |
| Strings | How are collation, case sensitivity, and accents/diacritics compared? |
| Nulls | Does null placement satisfy the application contract? |
| Total results | Does `Page` provide an accurate total as required and at acceptable cost? |
| Deep pages | Do large offsets cause excessive latency? |
| Changing data | Can reads miss or duplicate elements due to concurrent updates? |

Sorting by `price` then `id` makes ordering deterministic when multiple products have the same price. It does not automatically create a consistent snapshot across requests.

If the UI only needs to know whether more data remains to load, `Slice` may fit better than `Page`. However, that is a result-contract change that the application must accept.

If the new store fits cursor or keyset pagination better, do not pretend jumping to arbitrary page numbers keeps the same cost. Re-evaluate the contract instead of wrapping a new API under the old name.

## 10. Transactions, Versioning, and Auditing Require Separate Evaluation

### 10.1. Transactions

A `@Transactional` annotation does not guarantee the same atomic scope after switching stores.

Check the transaction manager, database deployment capabilities, and data scope covered by the transaction.

If a use case previously modified multiple aggregates in one transaction, determine whether the new store satisfies that requirement. When it does not, design another business-acceptable consistency mechanism; do not treat this as a mere configuration bug.

### 10.2. Optimistic Locking

If the application relies on a version field to detect stale updates, check the new store's annotations, mapping, and update paths.

A mapper that fails to preserve the version can break behavior even when the repository interface does not change.

Your verification suite should have two writers read the same version and then save changes sequentially. Expected outcomes must be defined clearly, such as rejecting the stale update rather than silently overwriting.

### 10.3. Auditing and Lifecycle

Abstractions such as created/modified timestamps and auditor sources can share meaning, yet activation and callbacks belong to specific integrations.

Check both standard write paths and custom update paths. Do not assume a callback runs for every bulk API.

Auditing is not automatically a full audit log, permission check, or cross-store synchronization mechanism.

### 10.4. Moving to Reactive Is a Larger Contract Change

If switching stores is accompanied by switching to reactive APIs, return types, call chains, and the transaction model must also be re-evaluated.

Do not treat calling block everywhere as proof that the old synchronous contract was ported equivalently.

## 11. Using Adapters to Preserve Application Contracts When Valuable

You can expose a product view decoupled from entities/documents:

```java
import java.math.BigDecimal;

public record ProductSnapshot(
    String id,
    String name,
    String category,
    BigDecimal price,
    boolean active
) {
}
```

Read contract:

```java
import java.math.BigDecimal;
import java.util.Optional;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;

public interface ProductCatalog {

    Optional<ProductSnapshot> findById(String id);

    Page<ProductSnapshot> findActiveInCategory(
        String category,
        BigDecimal maxPrice,
        Pageable pageable
    );
}
```

This example uses a Java record, suited for Java 17. The contract intentionally retains Commons pagination types while staying decoupled from both persistence types.

`ProductCatalog` is an application-owned interface; it does not extend a repository marker. Adapters must implement it themselves; the name `findActiveInCategory` is not automatically turned into a query by Spring Data.

In the JPA adapter method, result conversion might look like:

```java
return jpaProducts
    .findByActiveTrueAndCategoryAndPriceLessThanEqual(
        category,
        maxPrice,
        pageable
    )
    .map(mapper::toSnapshot);
```

The MongoDB adapter implements the corresponding intent with its repository and mapper. Variables in the snippet are adapter dependencies/parameters, not a standalone program.

This approach keeps the application service's read contract stable. It does not remove the need to verify behavior or automatically convert transactions.

If you want independence from Commons as well, the application can own its own page request and result types. In return, you must maintain their mapping and semantics. Add that extra layer of independence only when it brings practical benefit.

## 12. Building a Reference Dataset Before Evaluating

An intentional fixture:

| ID | Name | Category | Price | Active |
| --- | --- | --- | ---: | --- |
| ITEM-A | Mechanical keyboard | ACCESSORY | 1250000.00 | true |
| ITEM-B | Bluetooth mouse | ACCESSORY | 450000.00 | true |
| ITEM-C | Laptop stand | ACCESSORY | 450000.00 | true |
| ITEM-D | Sample headset | ACCESSORY | 400000.00 | false |
| ITEM-E | Monitor | DISPLAY | 3500000.00 | true |
| ITEM-F | Charging cable | CABLE | 150000.00 | true |

The application assigns the IDs in the fixture. Each environment must load them using mappings and persistence mechanisms proper to its store.

With the requirements:

- Category `ACCESSORY`.
- Active products only.
- Price at most `500000.00`.
- Sort by `price` ascending, then `id` ascending.
- Page size equal to 1.

The expected contract is two results, two pages; the first page is `ITEM-B`, the next page is `ITEM-C`.

This is a verification requirement for ID and price comparison in the example. If a store configuration yields a different result, identify the cause and fix the mapping/query or realign the contract rather than silently changing expectations per store.

Beyond the base fixture, include edge cases:

| Group | Cases to verify |
| --- | --- |
| ID | Present, missing, re-inserting legacy IDs, and representation conversion |
| Price | Equal to threshold, below/above threshold, and required precision |
| Strings | Case sensitivity, diacritics, and equivalent values per business rules |
| Null | Absent fields, null, and default values if the model allows |
| Concurrency | Two updates originating from the same version |
| Errors | Business constraints, write failures, and required rollbacks |
| Large data | Deep pages, total counts, and latency with realistic indexes |

## 13. Verifying the Same Contract Against Each Adapter

You can use a shared contract test class for the read flow, letting each environment supply its adapter and fixture.

Example using JUnit 5 with AssertJ:

```java
import java.math.BigDecimal;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

import static org.assertj.core.api.Assertions.assertThat;

abstract class ProductCatalogContract {

    protected abstract ProductCatalog catalog();

    protected abstract void resetAndSeed();

    @BeforeEach
    void prepareFixture() {
        resetAndSeed();
    }

    @Test
    void keepsTheExpectedFilterAndPageOrder() {
        Page<ProductSnapshot> first = catalog()
            .findActiveInCategory(
                "ACCESSORY",
                new BigDecimal("500000.00"),
                PageRequest.of(
                    0,
                    1,
                    Sort.by("price").ascending()
                        .and(Sort.by("id").ascending())
                )
            );

        assertThat(first.getTotalElements()).isEqualTo(2);
        assertThat(first.getTotalPages()).isEqualTo(2);

        assertThat(first.getContent())
            .extracting(ProductSnapshot::id)
            .containsExactly("ITEM-B");

        Page<ProductSnapshot> second = catalog()
            .findActiveInCategory(
                "ACCESSORY",
                new BigDecimal("500000.00"),
                first.nextPageable()
            );

        assertThat(second.getContent())
            .extracting(ProductSnapshot::id)
            .containsExactly("ITEM-C");

        assertThat(second.hasNext()).isFalse();
    }

    @Test
    void representsAMissingProductAsEmpty() {
        assertThat(
            catalog().findById("ITEM-MISSING")
        ).isEmpty();
    }
}
```

Each environment's subclass must supply the adapter, clean/seed the proper fixture, and manage test connections. This snippet is a contract verification harness, not a self-contained JPA or MongoDB infrastructure setup.

Do not write one expectation for JPA and a different expectation for MongoDB and then use both passing to conclude they are equivalent.

The test suite above illustrates only part of the read flow. Add verification for the capabilities actually used: saving, deleting, versioning, transactions, lifecycle, and errors.

The test environment must also be sufficiently representative. An embedded database can be useful for fast feedback, yet does not prove every behavior of a production relational database deployment.

The examples in this lesson are code and expectations for practice, not a claim that these checks have been executed.

## 14. Recording Conclusions per Capability

After evaluation, record concrete conclusions instead of a blanket "store-portable" label.

| Capability | Illustrative conclusion | Remaining work |
| --- | --- | --- |
| Read by ID | Keep contract | Preserve conversion rules and legacy IDs |
| Find by category/price | Keep intent, update mapping | Verify numeric representation and indexes |
| Projections | Keep DTO | Rewrite corresponding mapping/query |
| Store-specific queries | Keep fragment contract | Replace implementation per store |
| Pagination | Keep API if cost fits | Measure count and deep pages |
| Multi-object transactions | Not yet concluded from API | Verify capabilities and atomic boundaries |
| Auditing | Keep business requirement | Configure and verify write paths |

Conclusions in the table are example records, not results for every project.

A roadmap may include:

1. Lock down the requirements the application must preserve.
2. Inventory APIs and dependencies by store.
3. Design required mappings and adapters.
4. Run the same verification suite on representative environments.
5. Evaluate performance and errors under appropriate load.
6. Document what stays the same, what changes, and what remains unmet.

If a mandatory requirement is not supported by the new store, record it as a design gap. Source code compiling does not make that gap disappear.

## 15. Key Takeaways

Commons APIs create opportunities to reuse contracts and data-access organization. Actual portability also depends on mapping, query semantics, versioning, transactions, lifecycle, and operational characteristics of each store.

Evaluate using requirements and observable outcomes: **same input, exact results to preserve, same business guarantees, and acceptable cost**. When helpful, use adapters to keep application contracts stable; do not treat shared abstractions as a promise that all storage differences have been hidden away.