# Nullability, Default Values, and Insufficient Data to Construct an Entity

A query may execute successfully against a datastore and still fail to build a valid entity. The row exists, the document was read, yet the constructor needs a value the result did not supply, or the value received is `null` while the domain forbids it.

This lesson belongs to the **Object Instantiation and Properties** chapter of **Spring Data Commons**. The focus is the contract between source data, the mapping mechanism, and the created object. Examples connect to CRUD, projections, and auditing, while distinguishing Commons abstractions from concrete store-module behavior.

After this lesson, you will be able to determine whether a missing value is valid, choose the right place to apply defaults, and avoid constructing a seemingly complete entity from data that is actually partial.

## 1. Distinguish Four Situations Before Editing the Constructor

The following four states do not have the same meaning:

| State | Example | Question to answer |
| --- | --- | --- |
| Record not found | No row or document has the requested ID | How does the API represent no result? |
| Record exists but read data lacks property | Query only selects `id`, `sku`, omitting `quantity` | Are you using a partial result to build a full entity? |
| Property exists but value is `null` | Document has `quantity: null` or SQL column contains `NULL` | Does the domain allow unknown quantity? |
| Concrete value present | `quantity = 0`, `description = ""` | Is that value valid by business rules? |

In SQL, a column omitted from the result set differs from a selected column holding `NULL`. In document stores, a nonexistent field differs from an existing field holding null. Nevertheless, adapters and converters may translate different source states into the same Java value or handle them with module-specific rules.

Therefore, do not assume a constructor can always distinguish "not selected" from "selected as null". If that distinction must be preserved, express it in the read contract or read model and use the store's corresponding capabilities.

In particular:

```text
No record found                != Record exists but entity cannot be constructed
Unknown quantity               != quantity equals 0
No description                 != description is an empty string
Missing data due to projection != Domain allows that data to be absent
```

## 2. Nullability Is a Contract Across Multiple Layers

A property can be constrained at multiple places:

1. **Language data type:** `int` cannot represent null; `Integer` can represent null. Kotlin distinguishes `String` from `String?`.
2. **Domain contract:** an SKU may be required non-null and non-blank even though Java's `String` type itself allows null.
3. **Framework metadata and mechanisms:** nullability annotations, creator metadata, converters, and repository configuration each have distinct roles.
4. **Datastore schema:** `NOT NULL` constraints, document validation, or similar rules.
5. **Query contract:** does the result actually supply the required properties?

No single annotation automatically synchronizes all five layers.

For example, a `NOT NULL` column constraint does not help a query that omitted that column supply a value to the constructor. A Java field annotated as non-null does not fix old documents missing that field either.

When these layers conflict, fix the right contract: schema, legacy data, query, object type, or creator. Loosening the constructor to accept arbitrary data may make the error disappear immediately, yet leaves the object misrepresenting business semantics.

## 3. Example Immutable Entity with Required and Optional Properties

Suppose an application uses a module supporting the corresponding constructor mapping mechanism. The entity has this contract:

| Property | Contract |
| --- | --- |
| `id` | May be null on new creation awaiting store-assigned identifier, if the application's ID strategy supports it |
| `sku` | Required, non-null and not solely whitespace |
| `quantity` | Required, non-null and non-negative |
| `description` | Nullable because not every item has a description |

Java example:

```java
import java.beans.ConstructorProperties;
import java.util.Objects;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.PersistenceCreator;

public final class InventoryItem {

    @Id
    private final String id;
    private final String sku;
    private final Integer quantity;
    private final String description;

    @PersistenceCreator
    @ConstructorProperties({"id", "sku", "quantity", "description"})
    public InventoryItem(
            String id,
            String sku,
            Integer quantity,
            String description) {
        this.id = id;
        this.sku = Objects.requireNonNull(sku, "sku is required");
        this.quantity = Objects.requireNonNull(quantity, "quantity is required");
        this.description = description;

        if (sku.isBlank()) {
            throw new IllegalArgumentException("sku must not be blank");
        }
        if (quantity < 0) {
            throw new IllegalArgumentException("quantity must not be negative");
        }
    }

    public static InventoryItem createNew(String sku) {
        return new InventoryItem(null, sku, 0, null);
    }

    public String getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public Integer getQuantity() {
        return quantity;
    }

    public String getDescription() {
        return description;
    }
}
```

This is an example of an object and creator contract, not a complete configuration for every store. A concrete module still needs matching entity mappings, converters, and datastore configuration. In particular, do not use this example to infer that a JPA entity can skip a JPA provider's instantiation requirements.

`@PersistenceCreator` indicates the constructor intended for persistence in infrastructure supporting this annotation. `@ConstructorProperties` provides the property names corresponding to the arguments. They do not make null a valid value for `sku` or `quantity`.

### 3.1. New Creation Differs from Rehydration from Data

`createNew("SKU-42")` intentionally picks an initial quantity of 0. That is a business decision for the creation operation.

The constructor used to rehydrate the object does not automatically replace null with 0. If an existing record cannot supply `quantity`, it lacks sufficient data to represent a complete `InventoryItem` under the contract above.

This separation prevents a faulty inference:

```text
New items start with quantity = 0
                    does not imply
All legacy data missing quantity has quantity = 0
```

If the business confirms that quantity on all legacy data must be interpreted as 0, express that decision via an explicit compatibility strategy or migration.

### 3.2. Null ID Does Not Mean the Same Thing at Every Point in Time

A null ID in a new object can be valid under an ID generation strategy. A missing ID because a query omitted the key of an existing record is a different problem.

Do not blindly treat an entity read without an ID as a new entity. New-entity detection may rely on ID, version, or a store-specific strategy; missing these values can cause a later `save` to take an unintended path.

## 4. Primitives, Wrappers, and Nullability Annotations

### 4.1. Primitives Cannot Represent "Unknown"

If a property is:

```java
private final int quantity;
```

the object can only represent an integer. It cannot represent null to distinguish "unknown" from 0.

When source data is missing or null, a module may reject supplying a value to a primitive, skip an assignment step, or apply a specific conversion rule. Do not assume Spring Data Commons always converts null to 0.

Nor should you conclude the reverse—that seeing `quantity == 0` proves the store held 0. In a mutable model, a primitive field has Java's initial value of 0 and might never have been populated from data depending on the actual mapping path.

### 4.2. Wrappers Allow Representing Null, Yet Do Not Define Business Rules

Using `Integer` makes it possible to represent a missing state. The domain still must decide whether that state is valid.

In the `InventoryItem` example, `Integer` lets the input contract express a null case while the constructor explicitly rejects it. In a read model showing an "uncounted" inventory status, `Integer quantity` may be allowed to be null if that meaning is clearly documented.

Do not change `int` to `Integer` solely to silence an error and then ignore all callers that might unbox null.

### 4.3. Annotations Are Not Data Transformations

Annotations like `@Nullable` or a non-null annotation system describe contracts and can be analyzed or checked by supporting tools or frameworks. Exact behavior depends on the annotation system, version, and placement.

Do not assume a non-null annotation on a field will:

- Generate a fallback value when the datastore returns null.
- Automatically run all validations when reading objects.
- Create schema constraints across every store module.
- Check every property inside an object returned by a repository.

Similarly, Bean Validation annotations like `@NotNull` must be invoked via an appropriate validation mechanism. Do not assume every repository read automatically runs Bean Validation before or after entity creation.

## 5. Where Can Default Values Live?

The word "default" easily causes confusion because it can refer to several different mechanisms:

| Where default is placed | When does it take effect? | Does not guarantee by itself |
| --- | --- | --- |
| Java field initializer | When the instance is created per Java rules | Value survives if constructor or mapper overwrites it |
| Domain creation factory | When code invokes that specific factory | Automatic application when reading existing data |
| Logic in persistence constructor | When that constructor is chosen and executed | Distinguishing missing vs. explicit null if merged beforehand |
| Kotlin constructor default | When Kotlin materialization applies corresponding defaulting | Identical behavior across all creation paths and stores |
| Schema default | For write operations and conditions defined by the database | Filling columns omitted from a query or fixing old records |
| Expression in query or converter | When reading through that exact query or converter | Business suitability for all other read paths |

Choose where to place defaults based on business semantics and data lifecycle, rather than whichever spot makes an exception disappear fastest.

### 5.1. Java Field Initializers Can Be Overwritten

```java
public final class WorkflowState {

    private String status = "DRAFT";

    public WorkflowState(String status) {
        this.status = status;
    }

    public String getStatus() {
        return status;
    }
}
```

Calling:

```java
new WorkflowState(null).getStatus();
```

returns null. The initializer ran, yet the constructor overwrote it with the null argument.

A mapper populating properties after instantiation can also overwrite an initializer. If a mapper skips an absent property, the initializer might remain intact; that is behavior to verify per module and mapping path, not a universal guarantee for every entity.

### 5.2. Defaulting Inside a Constructor Is an Information-Losing Decision

```java
this.quantity = quantity == null ? 0 : quantity;
```

This line is valid Java, yet it collapses "no quantity" and "quantity equals 0". If missing data could stem from a broken query or an uncounted inventory item, merging those two states hides critical information.

Use it only when the business has clearly decided null means 0 in that exact context. If an unknown state must be preserved, use a type or read model capable of expressing that state.

### 5.3. Schema Defaults Are Primarily a Write Contract

A column default of 0 usually serves inserts under database-defined conditions, such as omitting the column from the insert statement. Do not assume passing an explicit `NULL` is also replaced by the default; that behavior depends on the database and schema.

In particular, a schema default does not add `quantity` to query results:

```sql
SELECT id, sku
FROM inventory_item
WHERE id = :id
```

The query does not select `quantity`. Even if every row in the table has a valid quantity, this result set still does not provide it to construct a complete entity.

## 6. Kotlin: Nullable Types and Constructor Defaults Have Special Semantics

With Spring Data's Kotlin-supporting materialization mechanism, parameters with default values can let Kotlin apply the default when the datastore provides no value or returns null along a supported mapping path.

Example:

```kotlin
import org.springframework.data.annotation.Id

data class CustomerProfile(
    @Id val id: String?,
    val displayName: String,
    val locale: String = "vi",
    val nickname: String? = null
) {
    init {
        require(displayName.isNotBlank())
        require(locale.isNotBlank())
    }
}
```

In a Kotlin mapping path supporting defaulting:

- `displayName` is non-nullable and has no default. Lacking a valid value can cause object creation to fail.
- `locale` is non-nullable yet has default `"vi"`. The defaulting mechanism can use that value when source data omits it or returns null.
- `nickname` is nullable with a default of null, so having no nickname fits the contract.
- An empty or whitespace-only string is still a non-null value. It does not trigger the default automatically; the `init` block in the example explicitly rejects it.

Do not generalize these conclusions to arbitrary Java reflection calls, serializers, or JPA providers merely because the class is written in Kotlin. You need a materialization path that supports Kotlin metadata and defaulting.

Defaulting can also erase the distinction between missing and explicit null. If a null field means something different from an absent field, do not rely on constructor defaults before confirming that data contract.

## 7. Partial Queries Should Return Partial Types

A common cause of insufficient data is optimizing a query by selecting only a few properties while still declaring the full entity as the return type.

For instance, a screen only needs ID and SKU:

```sql
SELECT id, sku
FROM inventory_item
ORDER BY sku
```

If this result feeds a creator that also requires `quantity`, the infrastructure faces missing data. Depending on the module, mapping may fail or produce partial state; never treat that as a complete entity safe for all operations.

A more suitable return type, in Java with record support, is:

```java
public record InventoryLabel(String id, String sku) {
}
```

Or use an interface projection if the module and query type support it:

```java
public interface InventoryLabelView {
    String getId();
    String getSku();
}
```

How queries are declared and how DTOs or projections are mapped must follow the store module's capabilities. Do not assume every store supports every projection kind or query syntax identically.

If the use case truly requires a complete `InventoryItem`, the query must supply all data required by the creator and property population. For the four-property model in this article, the corresponding full result shape is:

```sql
SELECT id, sku, quantity, description
FROM inventory_item
WHERE id = :id
```

These two SQL snippets only illustrate differences in selected data; they are not a universal query syntax for every Spring Data repository.

### 7.1. Do Not Save a Partial Object as If It Were Complete

If an entity is read missing properties and then saved back, the write can cause data loss or unexpected behavior depending on the store, entity management state, and write API.

For example, an unread `quantity` does not mean the user wants to update it to null or 0. If the goal is updating one property, use an appropriate update flow: read complete state and modify via domain methods, or use an explicit update operation supported by the module.

Using a DTO for UI screens cleanly separates "data needed for display" from "entity state sufficient to perform mutations".

## 8. Not Found and Unable to Construct Must Be Handled Differently

With a repository exposing:

```java
Optional<InventoryItem> findById(String id);
```

distinguish:

- No matching record exists: the `Optional` contract represents this as `Optional.empty()`.
- Data exists yet lacks required `quantity` or the constructor rejects `sku`: this is a materialization or data-contract error, not "not found".

Do not catch all read errors and return `Optional.empty()` just to make the API appear stable. Callers would be unable to distinguish a nonexistent ID from a corrupted record or a mis-mapped query.

Nor should you assume an entity property typed `Optional<Integer>` makes the converter automatically synthesize `Optional.empty()` for every missing value. `Optional` at the repository method boundary and a property type inside an entity are two different contracts; property-mapping support must be verified per module.

Error messages and outer wrapper exceptions may vary by store and version. When diagnosing, look at the root cause: missing parameter names, missing property, null for required parameter, failed type conversion, or business exception thrown by the constructor.

## 9. Legacy Data, Schema Evolution, and Intentional Defaults

Suppose version 1 of the system lacked `quantity`, while the new version requires it. Legacy data does not automatically become valid just because Java code added a field.

Consider these business-driven approaches:

| Approach | Appropriate when | What must be clarified |
| --- | --- | --- |
| Backfill or migration | A rule determines the right value for old data | Value source, data scope, and result verification |
| Time-bounded compatibility read | A transition period between versions is needed | Which states receive defaults and when compatibility logic is removed |
| Allow unknown state | The domain genuinely has cases with no value yet | Data type and business rules handling that state |
| Reject invalid records | No safe value can be inferred | How to detect and fix data at the source |

Do not invent a number just to make the constructor run. For example, a quantity of 0 might mislead the system into thinking an item is out of stock when inventory simply has not been counted yet.

### 9.1. A Converter Is a Boundary, Not a Blanket Error Hider

A specialized converter or adapter can translate an old storage model into a new domain model. When using this approach, the rule needs clear scope: which data formats are converted, which values are filled in, and when errors must be raised.

Do not write a global converter turning every null into an empty string or 0 across all properties. Different properties can give completely different meanings to null.

### 9.2. Query Defaults Must Also Follow Business Rules

In SQL, an expression like:

```sql
SELECT id, sku, COALESCE(quantity, 0) AS quantity, description
FROM inventory_item
WHERE id = :id
```

explicitly replaces null with 0 in the read result. That can be helpful if business rules specify it, yet it erases any trace of null and does not fix the value stored in the table.

Do not treat `COALESCE` as a universal fix for entity construction errors. In document stores or other technologies, syntax and capabilities differ; Commons does not define a shared fallback expression across all stores.

## 10. Auditing and Versioning Do Not Automatically Fill All Missing Data

Auditing properties such as creation timestamp or creator can be populated by auditing infrastructure at write-lifecycle points supported by the module, when auditing is configured properly.

That does not guarantee a legacy record always has auditing values, or that a partial query supplies enough data for the constructor. If the creator requires `createdAt` while read data lacks it, a post-instantiation callback cannot retroactively fix an object that failed to be created.

Do not default `createdAt` to "current time" when reading legacy data without a business decision. It would turn unknown historical information into a misleadingly precise timestamp.

Similarly, null on a `@Version` property may play a role in new-entity detection or optimistic locking depending on type and module. Do not replace null with 0 across the board and assume save behavior stays unchanged.

Distinguish:

```text
Values generated by infrastructure on new write
              differ from
Values required when reading an existing record
```

Auditing configuration, ID generation mechanisms, and versioning must be examined together with the store's actual entity lifecycle.

## 11. Verification Design via a Data Matrix

A test creating objects solely via `new` verifies the constructor, but not how the converter or repository reads data. Conversely, a successful read does not prove defaults were applied according to business semantics.

You can use the following matrix for `InventoryItem` after setting up an appropriate module and test data:

| Source data or scenario | Expectation under example contract |
| --- | --- |
| Valid SKU, quantity 5, non-null description | Entity created with exact values |
| Null description | Valid entity preserving null description |
| Absent description in a store supporting absent fields | Inspect mapper; if mapped to null, matches optional property |
| Quantity equals 0 | Valid entity preserving 0 |
| Null quantity | Read path must surface error per required-quantity contract |
| Absent or unselected quantity | Do not treat result as full entity; verify module behavior and fix query shape |
| Negative quantity | Creator invariant rejects when mapping uses that creator |
| Null or blank SKU | Creator rejects when used as configured |
| No record found | `findById` API returns empty per contract |
| New creation via domain factory | Quantity 0 is an intentional default |

Use test data that clearly separates states: null, 0, empty string, and a valid value. Do not lump them into a single fixture named "empty".

With Kotlin, add cases for omitted fields having defaults, fields returning null, and fields holding empty strings. Verify the behavior of the exact materialization path in use rather than only testing Kotlin constructor calls in application code.

For projections, verify the exact return type and that its required data is supplied. Do not force a projection to become an entity merely to reuse a `save` method.

## 12. Diagnostic Sequence When Data Is Insufficient to Build an Entity

Follow verifiable questions:

1. **Does a record exist?** Separate "not found" from object creation failure.
2. **Who is creating the object?** Store converter, Commons mapping, JPA provider, query DTO mapping, or fragment code?
3. **Which creator is selected?** Identify the actual constructor or factory and its parameter name metadata.
4. **What does source data supply?** Check whether the property was selected, explicitly null, or converted.
5. **What does the domain contract require?** Nullable, non-nullable, non-blank, non-negative, and intentional defaults are all distinct.
6. **Which default actually ran?** Field initializer, factory, Kotlin default, converter, or database default?
7. **Are you reading partial data while demanding a complete object?** If so, choose a projection or update the query.
8. **Is there a legacy data issue?** Consider migration or scoped compatibility reads rather than masking errors with a global fallback.

If a constructor throws an error, check the root cause before altering nullability. A "quantity is required" error can stem from a query omitting the column, not proof that the domain should allow null quantity.

If an object is created yet quantity unexpectedly equals 0, check whether it came from stored data, a Java default, a Kotlin default, a converter fallback, or a query expression. The exact same numeric value can originate from very different data contracts.

## 13. Hands-On Exercise

In a project with a configured store module:

1. Build the `InventoryItem` model with required SKU and quantity, and optional description.
2. Test the constructor separately and test the read path through a repository or converter.
3. Create records with quantity 0, null, and missing property if the store allows it; note differences between source data and values supplied by the mapper.
4. Execute a query selecting only ID and SKU, returning a corresponding DTO or projection.
5. Explain why that query is insufficient to build a full entity requiring quantity.
6. Add a creation factory choosing quantity 0 while keeping the persistence creator rejecting null quantity.
7. If using Kotlin, test constructor defaults on a supported mapping path and check both null and empty strings.
8. Propose how to handle legacy data lacking quantity based on business semantics, including the case where no value can be inferred.

The goal is creating semantically valid objects rather than merely creating objects. Defaults are only appropriate when they express an explicit decision; when data is genuinely insufficient, represent the missing state, fix the read path, or fix the data according to the contract.
