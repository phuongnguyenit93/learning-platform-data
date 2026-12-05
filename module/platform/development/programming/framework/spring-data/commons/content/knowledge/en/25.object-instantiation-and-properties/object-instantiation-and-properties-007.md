# Field Access, Accessors, and Derived Properties

In the **Object Instantiation and Properties** chapter of **SPRING_DATA_COMMONS**, this article explains how the mapping mechanism reads and assigns values via fields, getters/setters, or infrastructure accessors. From there, we distinguish stored properties from computed properties, design immutable objects, and avoid relying on setters that are never called.

The running examples cover contact details and inventory items. One field should be kept exactly as stored; one field is processed through a setter; a total value is computed from unit price and quantity. Each property's access path and storage policy must be chosen deliberately.

## 1. Scope of the Mapping Mechanism

The rules here apply to Spring Data modules that implement their own object mapping, such as MongoDB or Spring Data Relational. Spring Data JPA delegates entity mapping to the JPA provider; use JPA rules and annotations when working with JPA entities. This scope is stated in [Object Mapping Fundamentals](https://docs.spring.io/spring-data/commons/reference/object-mapping.html).

The Java classes in this article illustrate domain models. They do not yet include connection configuration, concrete repositories, or converters for a specific datastore. To practice actual reads and writes, choose a module and add matching mappings.

In the examples:

- `@Id`, `@Transient`, and `@AccessType` are imported from `org.springframework.data.annotation`.
- Each public class resides in its corresponding Java file.
- Constructors taking parameters require suitable parameter name metadata, such as compiling with `-parameters`.
- Converting data types from the store remains the responsibility of the module's converter.

Do not infer that because a property population mechanism works, every store supports the same queries, key types, or update strategies.

## 2. Distinguishing Fields, Properties, and Two Meanings of Accessor

| Concept | Meaning | Example |
| --- | --- | --- |
| Field | Actual member variable inside the class | `private String displayName` |
| Domain property | A piece of state or information on the object | Customer's display name |
| Persistent property | Property managed by mapping infrastructure via metadata | Name, type, field, getter, setter, access policy |
| Java accessor | Method used to read or modify a property | `getDisplayName()`, `setDisplayName(...)` |
| Infrastructure accessor | Intermediary object helping the framework access properties | `PersistentPropertyAccessor<T>` |

Not every method starting with `get` needs to become stored data. Conversely, a private field without a public setter can still be managed by the mapper.

`PersistentProperty` metadata can provide the corresponding field, getter, setter, or wither; some members may not exist. See [PersistentProperty API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/mapping/PersistentProperty.html).

Two separate questions must be answered:

1. Does this property belong to the persistence model?
2. If so, through which path does the framework access its value?

`@Transient` relates to the first question. `@AccessType` relates to the second question. Switching from field access to property access does not exclude a property from stored data.

## 3. Where Property Population Fits in the Read Process

The mapper first creates an instance via the selected creator. Remaining properties are populated afterward; properties already received by the creator are not reassigned by default. For properties requiring population, the mechanism supports withers or copies for immutable types, setters when using property access, and direct field assignment where appropriate. The identifier is prioritized if it was not already received by the creator. See [Property population](https://docs.spring.io/spring-data/commons/reference/object-mapping.html#mapping.property-population).

You can picture the responsibilities as:

~~~text
Data from store
  → convert and resolve inputs for creator
  → create instance
  → populate properties not yet received by creator
  → return final object
~~~

Crucially, **there is no guarantee that every property goes through a setter**.

A setter existing in source code does not prove the mapper uses it. Even when property access is configured, a property already supplied through the constructor may need no subsequent assignment step.

Nor is the sequence above a contract allowing you to write setters that arbitrarily depend on the state of other fields. When a setter is called during population, the object might not yet have all remaining properties populated.

## 4. Example Contrasting Field Access and Property Access

### 4.1. Model with Two Access Paths

~~~java
package com.acme.mapping;

import org.springframework.data.annotation.AccessType;
import org.springframework.data.annotation.AccessType.Type;
import org.springframework.data.annotation.Id;

public class CustomerContact {

    @Id
    private final String id;

    @AccessType(Type.PROPERTY)
    private String displayName;

    private String email;

    public CustomerContact(String id) {
        this.id = id;
    }

    public String getId() {
        return id;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName =
                displayName == null ? null : displayName.strip();
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email == null ? null : email.strip();
    }
}
~~~

Both setters contain logic to strip leading and trailing whitespace. However, only `displayName` specifies property access.

Under the `@AccessType` contract, the default is field access; you can select `FIELD` or `PROPERTY`. The annotation can be placed on a type or supported member. See [AccessType API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/annotation/AccessType.html).

In the example:

- `id` is received by the constructor.
- `displayName` still needs population and uses the setter as configured.
- `email` still needs population and keeps the default field access policy.

### 4.2. Values Can Differ Even When Setters Look Identical

Suppose the data source supplies:

~~~text
id          = "C-14"
displayName = "  Lan  "
email       = "  lan@example.com  "
~~~

When materialized with the configuration above:

| Property | Path receiving value | Value in object |
| --- | --- | --- |
| `id` | Constructor | `"C-14"` |
| `displayName` | Setter | `"Lan"` |
| `email` | Field | `"  lan@example.com  "` |

The `setEmail` setter remains useful for explicit calls from application code, yet it does not become the mapper's default assignment path simply by existing.

If normalizing email is a mandatory invariant, this design does not enforce that invariant across all object-creation entry points. Place the policy where it covers all entry paths, or deliberately align constructors and access paths.

### 4.3. Adding Constructor Parameters Can Change the Processing Path

Consider a variant **replacing the current constructor** with:

~~~java
public CustomerContact(
        String id,
        String displayName,
        String email) {
    this.id = id;
    this.displayName = displayName;
    this.email = email;
}
~~~

This is a replacement constructor, not a request to add an overloaded constructor to the previous example.

If this constructor is used as the creator, `displayName` is already received and assigned right at instantiation. Do not expect the setter to run afterward to strip whitespace.

If you want the same rule on both paths, you can:

- Extract the pure normalization into a shared function.
- Call that function from constructors and intentional mutation methods.
- Or decide that persistence must preserve stored data as-is, and normalization only occurs on new business operations.

The last choice depends on data semantics. Reading legacy data and automatically normalizing it can cause unintended state changes.

## 5. Getters Can Also Affect Written Values

Property access does not involve setters alone. When reading a persistent property's value via an accessor path, the getter must accurately reflect the value expected by the persistence contract.

Example of a getter meant for display:

~~~java
public String getDisplayName() {
    return "Customer: " + displayName;
}
~~~

If this getter sits on a persistent property using property access, the prefixed string may become the value the mapper reads to write back. The getter is no longer merely UI presentation logic.

A cleaner design keeps the state getter simple and separates presentation:

~~~java
public String getDisplayName() {
    return displayName;
}

@org.springframework.data.annotation.Transient
public String getDisplayLabel() {
    return "Customer: " + displayName;
}
~~~

Getters serving mapping should have stable semantics, reasonable cost, and avoid side effects. Do not put notification dispatch, business counter increments, or data writes inside getters.

You should also avoid getters that silently query a datastore. Serialization, entity saving, or rendering a list screen may invoke getters many times, making cost and query counts unpredictable.

Validation logic in setters needs similar scrutiny. If a setter requires two other properties to already be assigned, materializing in a different order can cause validation to fail even though the complete record is valid.

## 6. Infrastructure Accessors and Immutable Objects

With immutable objects, "setting a property" does not necessarily mutate the current instance. It can produce a new instance holding the replacement value.

Example:

~~~java
package com.acme.mapping;

import org.springframework.data.annotation.Id;

public final class StockEntry {

    @Id
    private final Long id;

    private final String sku;
    private final int quantity;

    public StockEntry(Long id, String sku, int quantity) {
        this.id = id;
        this.sku = sku;
        this.quantity = quantity;
    }

    public StockEntry withId(Long id) {
        return new StockEntry(id, this.sku, this.quantity);
    }

    public Long getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public int getQuantity() {
        return quantity;
    }
}
~~~

Typical Java calls:

~~~java
StockEntry original = new StockEntry(null, "BOOK-01", 3);
StockEntry identified = original.withId(42L);

// original.getId() is still null.
// identified.getId() is 42L.
~~~

The wither must preserve unchanged properties. If `withId` forgets to pass `quantity`, updating the identifier will drop other data.

`PersistentPropertyAccessor` can hold a new instance after applying a change. Its contract requires retrieving the current object via `getBean()`; the reference may change across updates. See [PersistentPropertyAccessor API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/mapping/PersistentPropertyAccessor.html).

Illustrative example at the infrastructure layer, assuming metadata and the id property were obtained from the same model:

~~~java
PersistentPropertyAccessor<StockEntry> accessor =
        metadata.getPropertyAccessor(original);

accessor.setProperty(idProperty, 42L);

StockEntry updated = accessor.getBean();
~~~

`PersistentPropertyAccessor` and metadata types belong to `org.springframework.data.mapping`. This is a sketch using the metadata API, not service code you write for every repository.

Applications calling repositories typically only need to use the returned result properly:

~~~java
StockEntry saved = stockRepository.save(candidate);
~~~

The `stockRepository` variable above is assumed to be injected with an appropriate repository type. The `CrudRepository.save` contract requires continuing to use the returned instance because saving may replace the instance. See [CrudRepository API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/CrudRepository.html).

Having a wither does not mean the datastore automatically generates IDs or every operation invokes the wither. Identifier strategy, conversion capabilities, and update paths still depend on the module.

## 7. Derived Properties Computed from Current State

A derived property is a value computable from other information. For example, inventory value:

~~~text
stockValue = unitPrice × quantity
~~~

If this value is only needed in the application, it can be computed inside a getter and not stored separately:

~~~java
package com.acme.mapping;

import java.math.BigDecimal;
import java.util.Objects;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Transient;

public final class InventoryItem {

    @Id
    private final String id;

    private final BigDecimal unitPrice;
    private final int quantity;

    public InventoryItem(
            String id,
            BigDecimal unitPrice,
            int quantity) {
        this.id = id;
        this.unitPrice = Objects.requireNonNull(unitPrice, "unitPrice");

        if (unitPrice.signum() < 0) {
            throw new IllegalArgumentException("unitPrice must not be negative");
        }

        if (quantity < 0) {
            throw new IllegalArgumentException("quantity must not be negative");
        }

        this.quantity = quantity;
    }

    public String getId() {
        return id;
    }

    public BigDecimal getUnitPrice() {
        return unitPrice;
    }

    public int getQuantity() {
        return quantity;
    }

    @Transient
    public BigDecimal getStockValue() {
        return unitPrice.multiply(BigDecimal.valueOf(quantity));
    }
}
~~~

Usage example:

~~~java
InventoryItem item = new InventoryItem(
        "BOOK-01",
        new BigDecimal("125000"),
        3
);

BigDecimal stockValue = item.getStockValue();
// Numeric value is 375000.
~~~

In this design:

- Data sources are `unitPrice` and `quantity`.
- There is no cached `stockValue` field.
- The getter expresses a pure calculation.
- The annotation explicitly states this value is not part of persisted data.

The constructor rejects negative prices and negative quantities. That also means historical data violating the rule might fail to read; handle data cleanup or compatibility policies when introducing the model to a live system.

Spring Data's `@Transient` excludes a property from persistence mechanisms. It is independent of Java Serialization's `transient` keyword. See [Transient API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/annotation/Transient.html).

Do not infer that this annotation simultaneously hides the value from JSON, logs, or UI. Each mechanism has its own contract.

## 8. Derived Values Stored as a Snapshot

Sometimes a computed result must be persisted: for reporting, fast querying, or preserving the output of a business rule as of an earlier point in time.

In that case, the derived value becomes an intentional part of persistent state:

~~~java
package com.acme.mapping;

import java.math.BigDecimal;

import org.springframework.data.annotation.Id;

public final class ValuationSnapshot {

    @Id
    private final String id;

    private final BigDecimal unitPrice;
    private final int quantity;
    private final BigDecimal total;

    public ValuationSnapshot(
            String id,
            BigDecimal unitPrice,
            int quantity,
            BigDecimal total) {
        this.id = id;
        this.unitPrice = unitPrice;
        this.quantity = quantity;
        this.total = total;
    }

    public static ValuationSnapshot capture(
            String id,
            BigDecimal unitPrice,
            int quantity) {
        BigDecimal total =
                unitPrice.multiply(BigDecimal.valueOf(quantity));

        return new ValuationSnapshot(
                id,
                unitPrice,
                quantity,
                total
        );
    }

    public String getId() {
        return id;
    }

    public BigDecimal getUnitPrice() {
        return unitPrice;
    }

    public int getQuantity() {
        return quantity;
    }

    public BigDecimal getTotal() {
        return total;
    }
}
~~~

The `capture` factory captures the calculation when taking a new snapshot. The full constructor allows restoring the stored `total` value.

The example deliberately separates two policies:

| Action | Policy for total |
| --- | --- |
| Capturing a new snapshot | Compute from input data |
| Reading a stored snapshot | Accept the stored result |
| Changing the business formula | Do not overwrite old snapshots by default |

In a real system, add validation and determine how immutable the snapshot should be. If updates to unit price or quantity are allowed, define a policy for keeping `total` synchronized.

If every record must follow the exact same current formula, redundant data introduces an extra consistency constraint. All write paths—repositories, templates, bulk updates, and data import jobs—must be reviewed.

For totals involving taxes, discounts, or rounding rules, simple multiplication may not suffice. Store or identify the inputs and rule versions needed to explain the snapshot.

## 9. Trap: A Final Field Computed in the Constructor Yet Still Persistent

An error-prone design:

~~~java
package com.acme.mapping;

import java.math.BigDecimal;

public final class BrokenStockTotal {

    private final BigDecimal unitPrice;
    private final int quantity;
    private final BigDecimal total;

    public BrokenStockTotal(BigDecimal unitPrice, int quantity) {
        this.unitPrice = unitPrice;
        this.quantity = quantity;
        this.total =
                unitPrice.multiply(BigDecimal.valueOf(quantity));
    }

    public BigDecimal getUnitPrice() {
        return unitPrice;
    }

    public int getQuantity() {
        return quantity;
    }

    public BigDecimal getTotal() {
        return total;
    }
}
~~~

From Java's perspective, the constructor assigned `total`. However, `total` is neither in the creator parameter list nor excluded from persistence.

The mapper does not analyze the constructor body by default to realize this field was already computed properly. If it needs to restore `total` as a persistent property, the design lacks a setter, wither, or matching constructor parameter to supply the value cleanly.

Fixes must be based on data semantics:

| Intended meaning | Design direction |
| --- | --- |
| Total is always derived from current state | Computed getter, exclude property from persistence |
| Total is a result to preserve from the store | Include `total` in the full creator |
| Total is an unstored internal cache | Exclude cache field from persistence and manage cache lifecycle |
| Deliberately recompute even if store has old value | Design explicit rehydration and migration policy |

In special cases, a creator might accept the property's parameter while the application intentionally recomputes the value rather than using stored data. That must be an explicit decision: the in-memory object may differ from the data the store uses for filtering or sorting.

Do not rely on mutating final fields via reflection as the foundation of a design. A model with a full constructor or an explicit non-persistent policy is much easier to verify.

## 10. Computed Values Do Not Automatically Become Query Capabilities

"Derived property" and "derived query" are two different concepts:

- A derived property describes how a value is calculated.
- A derived query describes how the infrastructure parses repository method names to generate queries.

The `getStockValue()` getter in `InventoryItem` is Java code. It does not automatically turn into a multiplication expression executed inside the datastore.

Therefore, do not assume the following operations work merely because the getter exists:

~~~java
// Not a supported guarantee:
// findByStockValueGreaterThan(...)
// Sort.by("stockValue")
~~~

Likewise, a non-persistent property does not automatically become a Query by Example predicate in the store. Check exactly which properties and operations your module supports.

If you need to filter or sort by a computed value, options may include:

- Queries with expressions or aggregations supported by the store.
- A persisted and synchronized derived column or field.
- A read model or projection tailored for that need.
- Computing in the application when the dataset is small and scope allows.

Do not treat these options as equivalent in cost or correctness. For instance, fetching one page of 20 rows and sorting by a getter in Java only sorts those 20 rows; it does not produce the true top page across the entire dataset.

A derived getter on a projection can be useful for display, yet it does not prove the store filtered, summed, or sorted by that value.

## 11. Do Not Let a Derived Cache Drift from Its Source

Suppose a mutable model stores all three fields:

~~~text
unitPrice
quantity
cachedStockValue
~~~

If the cache is computed only in the constructor, a subsequent call changing quantity can leave the cache stale:

~~~text
Initially: quantity = 2, cachedStockValue = 200
After edit: quantity = 5, cachedStockValue still = 200
~~~

Adding `@Transient` to the cache only prevents persisting the cache; the annotation does not recompute the cache when inputs change.

Clearer alternatives are usually:

- Compute directly in the getter if the calculation is cheap.
- Use immutable objects and recreate all related state on every change.
- Consolidate business mutations into a method that maintains full invariants.
- If caching is needed, invalidate or update it across every mutation path.

Do not rely on setters to maintain caches if the mapper can assign fields directly or if a constructor takes all data. Verify every creation and mutation path, including persistence paths.

Values depending on current time, current user, or locale carry their own caveats. A localized display label should not be treated as stable persistent state simply because the application exposes a getter for it.

## 12. Runtime Details and Abstraction Limits

Infrastructure accessors can be optimized via runtime-generated code; accessing private fields does not necessarily go through public setters. Visibility rules, class structure, and the Java runtime environment affect the actual execution path.

Do not bake fixed speedup ratios into application design decisions. If mapping is an actual bottleneck, measure on the specific module, data, and runtime in use.

The core design principles remain unchanged:

- Provide a rehydration path carrying all required data.
- Keep fields and getters of the same persistent property semantically consistent.
- Use annotations from the right namespace and for the right purpose.
- Do not assume lacking a setter prevents a property from being persisted.
- Do not assume having a setter guarantees the setter will be called.
- For immutable objects, retain and use the latest instance.

If inheritance gives a superclass and subclass fields with the same name, check for metadata conflicts and data semantics. Distinct names are usually clearer than expecting one class's field or setter to represent both pieces of state.

Properties managed by auditing or the store also need an appropriate path to receive values. Placing an auditing annotation on a field does not by itself lift constraints on constructors, withers, or property mutability.

## 13. Verification Plan and Diagnosis

The scenarios below are a verification plan for learners, not test outputs included with this article:

| Scenario | What to confirm |
| --- | --- |
| `CustomerContact` with initial configuration | `displayName` goes via setter, `email` stays on field path |
| Creator receives `displayName` directly | Do not rely on an extra setter call |
| Getter using property access transforms value | Mapper writes value matching the chosen contract |
| Calling `withId` | Other properties are preserved and old instance is unchanged |
| Accessor creates a copy | Latest instance retrieved via `getBean` |
| Unpersisted `stockValue` getter | Written data omits this computed property |
| Snapshot storing `total` | Reading back preserves stored `total` |
| Changing `quantity` in mutable model | Derived cache never becomes stale |
| Filtering or sorting by computed value | Executed at the right layer and data scope |

Check both read and write directions. An object looking right after `findById` does not prove data was written properly, especially when getters transform values.

You can diagnose step by step with these questions:

1. Is the property actually registered in the persistence model?
2. Has it already been received by the creator?
3. Does metadata select field or property access?
4. If immutable, is there a matching wither or copy path?
5. Is the inspected object the latest resulting instance?
6. Does an incorrect value originate from stored data, type conversion, or accessor logic?
7. If it is a derived property, does the system intend to recompute it or preserve a snapshot?

Calling a setter directly only proves the setter logic runs. To confirm the mapper uses the setter, materialize through the converter or repository of your chosen module.

When checking non-persistent properties, inspect the actual data written using a tool appropriate for the store. Do not rely solely on JSON from an API, since JSON serialization and persistence are two separate paths.

## 14. Hands-On Exercise: Order Line Model

Design `OrderLine` with `id`, `unitPrice`, `quantity`, and a display label.

Requirements:

1. Explicitly choose field access or property access for each persisted property.
2. Do not depend on a setter to enforce a rule that the creator might bypass.
3. Provide `lineTotal` computed from current state and exclude it from persistence.
4. Create a separate snapshot model if a total locked under an old rule must be preserved.
5. For an immutable ID, provide an appropriate rehydration or value-replacement path and retain the returned instance.
6. Explain how to filter and sort the entire dataset by total amount if business logic requires it.

Use a test record with whitespace in the label and a snapshot total differing from the value computed by the current formula. Those two facts let you observe the exact accessor path and catch accidental changes to data meaning on read-back.
