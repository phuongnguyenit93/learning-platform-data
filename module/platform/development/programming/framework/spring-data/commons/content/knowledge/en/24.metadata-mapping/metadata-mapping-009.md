# @AccessType, @ReadOnlyProperty, and Store-Applied Semantics

## 1. Shared Metadata Does Not Mean Identical Storage Behavior

Spring Data Commons provides shared abstractions and annotations used across many Spring Data modules. Among them, two annotations commonly appear when building mapping models:

```java
import org.springframework.data.annotation.AccessType;
import org.springframework.data.annotation.ReadOnlyProperty;
```

They answer two different questions:

- `@AccessType`: does the mapping infrastructure access the property value via field or via accessor?
- `@ReadOnlyProperty`: is the property included in the write process performed by a mapper that supports this annotation?

Commons describes metadata. The data store module, mapping converters, and concrete execution path decide how that metadata affects storage operations.

For example, omitting a property from an SQL `UPDATE` statement and omitting a field from a document used to replace an entire record can lead to very different outcomes. You cannot look only at an annotation's name to conclude that old data in the store is definitely preserved.

The goal of this lesson is to read metadata accurately, choose the right access mechanism, and verify the impact on the store in use.

## 2. Two Mapping Directions and Two Kinds of "Reading"

First, identify the data direction:

```text
Load direction:
Store → decoded value → constructor/property accessor → object

Save direction:
Object → mapper extracts values → record/document/statement → Store
```

The word "read" can be confusing because it might mean:

1. Reading a record from the database to construct an object.
2. Reading a value from an object to prepare to write to the database.

In this lesson:

- **Loading from the store** is the database → object direction.
- **Writing to the store** is the object → database direction.
- **Field access** and **property access** are how the mapper interacts with Java objects, not how the database reads disk blocks or uses indexes.

A field marked with `@ReadOnlyProperty` can still be loaded from the store. This annotation does not mean "the mapper is forbidden from setting the value on the Java field."

## 3. @AccessType: Choosing Field Access or Property Access

### 3.1. Two Access Modes

```java
@AccessType(AccessType.Type.FIELD)
```

With field access, the mapper works directly with the field according to the accessor mechanism used by the mapping infrastructure.

```java
@AccessType(AccessType.Type.PROPERTY)
```

With property access, the mapper uses the property's accessors, such as the appropriate getter and setter, in steps requiring property access.

| Question | Field access | Property access |
| --- | --- | --- |
| Reading object value when writing to store | Read from field | Call matching getter |
| Assigning property after object creation | Set field if property allows | Call setter or matching accessor mechanism |
| Does setter logic necessarily run? | Should not be expected | May run when mapper performs population via setter |
| Can getter logic affect persisted data? | Getter does not determine field-access values | Yes, if mapper reads values through that getter |
| Does it change column or field names in store? | No | No |

In Commons' mapping model, field access is typically the default choice. Check actual configuration and module rules if the model has other annotations, inherited properties, or special accessors.

Do not interpret "direct" as forcing a specific reflection call. The framework may generate an optimized accessor or use another mechanism to deliver the same access semantics.

### 3.2. Field Access Example

```java
import org.springframework.data.annotation.AccessType;

import java.util.Locale;

@AccessType(AccessType.Type.FIELD)
public class ProductCode {

    private String sku;

    public ProductCode() {
    }

    public String getSku() {
        return sku;
    }

    public void setSku(String sku) {
        this.sku = normalize(sku);
    }

    private static String normalize(String value) {
        if (value == null) {
            throw new IllegalArgumentException("sku must not be null");
        }
        return value.trim().toUpperCase(Locale.ROOT);
    }
}
```

If the mapper instantiates the object using the no-arg constructor and assigns `sku` via field access, the `normalize` logic inside the setter is not a mandatory step during loading.

Suppose the store contains `" ab-10 "`. The object may receive that exact value via field access, even though calling `setSku(" ab-10 ")` from application code would produce `"AB-10"`.

This is why you should not place a mandatory domain invariant solely in a setter and assume every data-loading path goes through that setter.

### 3.3. Overriding for a Single Property

Keeping the class above and replacing the field declaration with:

```java
@AccessType(AccessType.Type.PROPERTY)
private String sku;
```

The property-level annotation overrides the class-level access choice for that property, when the mapper uses this metadata.

With a no-arg constructor and appropriate accessor pair, the population step via the setter will normalize the value:

```text
Value from store: " ab-10 "
    → setSku(...)
    → Value in object: "AB-10"
```

When writing, the getter returns `"AB-10"`. A load-then-save cycle can therefore transform data, even when business code did not deliberately modify SKU.

This transformation may be intentional, but it must be designed and verified. Do not use a mapping setter to silently "clean up" historical data if the application needs to preserve the original value.

### 3.4. Watch Out for Getters with Computation or Side Effects

Getters used for property access should behave predictably:

```java
public String getSku() {
    return sku;
}
```

A getter that both reads and mutates state can cause unpredictable behavior when the mapper invokes it multiple times:

```java
// Avoid using as a mapping accessor.
public String getSku() {
    this.sku = this.sku + "-READ";
    return this.sku;
}
```

A getter returning a display-formatted string can also cause persisted data to differ from intended domain data. For instance, a getter returning a price with a currency symbol is unsuitable as an accessor for a numeric property.

If a value is needed purely for display, separate it from persistent properties or exclude it from mapping using the appropriate mechanism, rather than altering the semantics of a persisted property's getter.

## 4. @AccessType Does Not Replace Object Creation Strategy

Entity loading typically has two distinct steps:

1. Selecting an appropriate constructor or factory to instantiate the object.
2. Populating remaining properties, if needed.

A value passed directly into a persistence constructor does not have to go through a setter, even when an accessor exists for that property.

For immutable objects, the framework may need to create a new instance, using a constructor or wither according to the module's mapping capabilities. Merely adding `@AccessType(PROPERTY)` does not generate a setter and does not make an immutable property mutable.

Therefore, when analyzing behavior, ask:

- Which constructor or factory did the mapper select?
- Which properties are supplied immediately during object creation?
- Which properties still require population?
- Do fields, setters, or withers satisfy the requirements of that population path?

The `ProductCode` example above intentionally has a no-arg constructor and a mutable field to highlight the difference between field access and setter access. Do not blindly apply the conclusion "the setter is definitely called" to every record or immutable entity.

An invariant-enforcing constructor can be useful for the domain, but persistence constructor selection and object reconstruction capabilities must still fit the module in use.

## 5. @ReadOnlyProperty: Loadable, Excluded from Mapper-Managed Writes

Declaration:

```java
@ReadOnlyProperty
private java.math.BigDecimal lineTotal;
```

Intended meaning in a mapping implementation supporting the annotation:

- The property remains part of the mapping model so it can receive values read from the store.
- The mapper does not include this property as one to write to the store.
- Modifying the value in the object creates no obligation for the mapper to write it to the database.

This is a suitable choice for properties managed by the database or another process, provided the specific store and write path apply the necessary semantics.

### 5.1. What the Annotation Does Not Provide on Its Own

`@ReadOnlyProperty` does not by itself:

- Create a generated column, default value, or trigger.
- Recompute the value after each setter call.
- Query the database again to fetch the newly generated value.
- Make the Java field `final`.
- Prevent application code from calling the setter.
- Prevent manual SQL or a native client from modifying the data.
- Configure database permissions.
- Guarantee the old field is preserved when a save operation replaces the whole document.

If the database has no value to return or the query does not select the corresponding column, the annotation does not conjure a meaningful value.

### 5.2. Comparison with Similar Concepts

| Declaration or Mechanism | Core Meaning | Directly Replaces @ReadOnlyProperty? |
| --- | --- | --- |
| Spring Data `@ReadOnlyProperty` | Excludes property from write path managed by supporting mappers, still loadable from store | This is the semantics under discussion |
| Spring Data `@Transient` | Excludes property from normal mapping | No; typically also does not load that property from persistent data |
| `final` field | Java assignment constraint | No; a final field can still be a persistent property |
| No public setter | Restricts mutation API for callers | No; field access or constructor mapping can still use the property |
| `@Transactional(readOnly = true)` | Transaction attribute per transaction manager and infrastructure | No; not a field mapping annotation |
| JPA `@Column(insertable = false, updatable = false)` | Column write configuration managed by the JPA provider | Separate JPA mechanism, not an interchangeable Commons annotation |
| Database read-only privileges | Restricts account operations on the database side | No; this is a store permission enforcement mechanism |

In particular, do not combine `@Transient` with `@ReadOnlyProperty` expecting a field that is "read but not written." Once the property is excluded from mapping, loading it from the store may no longer be satisfied either.

## 6. Combining Both Annotations: Two Independent Axes

Example:

```java
@AccessType(AccessType.Type.PROPERTY)
@ReadOnlyProperty
private java.time.Instant generatedAt;
```

Metadata can be read as follows:

1. When accessing the property via an accessor mechanism, use property access.
2. When the mapper decides which properties participate in writes, this property is excluded from the write direction if the module supports `@ReadOnlyProperty`.
3. When loading values from the store, the mapper may still need an appropriate constructor or setter to place the value into the object.

| Access type | Read-only | When mapper prepares to write property | When mapper loads property |
| --- | --- | --- | --- |
| FIELD | No | May read value from field | May set field or pass to object creation step |
| PROPERTY | No | May read value via getter | May populate via setter or pass to object creation step |
| FIELD | Yes | Excluded from write path of supporting mapper | Can still load and set field |
| PROPERTY | Yes | Excluded from write path of supporting mapper | Still needs a load path compatible with the object model |

This table describes metadata meaning, not a guarantee of the call order of internal methods. A mapper may check metadata first and avoid calling the getter of a property excluded from the write path.

If a property only has a getter, no assignable field, no setter, and is not accepted by the constructor, reading it from the store may lack a valid population path. `@ReadOnlyProperty` cannot fix an object design missing that initialization path.

## 7. Spring Data JDBC Example: Database-Computed Line Total Column

### 7.1. Data Schema

Assume PostgreSQL with the following table:

```sql
CREATE TABLE invoice_line (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    quantity integer NOT NULL,
    unit_price numeric(12, 2) NOT NULL,
    line_total numeric(14, 2)
        GENERATED ALWAYS AS (quantity * unit_price) STORED
);
```

This SQL uses PostgreSQL's generated column syntax; other databases may require different DDL.

The database is responsible for computing `line_total`. The application writes quantity and unit price, then reads the database-computed total.

### 7.2. Entity

```java
import org.springframework.data.annotation.AccessType;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.ReadOnlyProperty;
import org.springframework.data.relational.core.mapping.Table;

import java.math.BigDecimal;

@Table("invoice_line")
@AccessType(AccessType.Type.FIELD)
public class InvoiceLine {

    @Id
    private Long id;

    private int quantity;

    private BigDecimal unitPrice;

    @ReadOnlyProperty
    private BigDecimal lineTotal;

    public InvoiceLine() {
    }

    public Long getId() {
        return id;
    }

    public int getQuantity() {
        return quantity;
    }

    public void setQuantity(int quantity) {
        this.quantity = quantity;
    }

    public BigDecimal getUnitPrice() {
        return unitPrice;
    }

    public void setUnitPrice(BigDecimal unitPrice) {
        this.unitPrice = unitPrice;
    }

    public BigDecimal getLineTotal() {
        return lineTotal;
    }

    public void setLineTotal(BigDecimal lineTotal) {
        this.lineTotal = lineTotal;
    }
}
```

The example assumes a naming strategy mapping `unitPrice` to `unit_price` and `lineTotal` to `line_total`. If the application uses a different naming strategy, declare column names explicitly with the appropriate relational annotation.

The `setLineTotal` setter is kept to show that read-only mapping does not mean the Java object is immutable. In real domain design, you can restrict the setter API if you do not want business code modifying this value directly.

### 7.3. Repository and Write–Read Flow

```java
import org.springframework.data.repository.CrudRepository;

public interface InvoiceLineRepository
        extends CrudRepository<InvoiceLine, Long> {
}
```

Usage snippet, assuming the repository is configured by Spring Data JDBC:

```java
InvoiceLine draft = new InvoiceLine();
draft.setQuantity(4);
draft.setUnitPrice(new java.math.BigDecimal("25.00"));

// Object can be modified, but this value is not the mapper's write source.
draft.setLineTotal(new java.math.BigDecimal("999.00"));

InvoiceLine saved = repository.save(draft);

InvoiceLine reloaded = repository.findById(saved.getId())
        .orElseThrow(() -> new IllegalStateException("Invoice line not found"));

System.out.println(reloaded.getLineTotal()); // Numeric value corresponding to 100.00
```

In a JDBC write path supporting `@ReadOnlyProperty`, the conceptual SQL simplifies to:

```sql
INSERT INTO invoice_line (quantity, unit_price)
VALUES (?, ?);

UPDATE invoice_line
SET quantity = ?, unit_price = ?
WHERE id = ?;
```

`line_total` is not a column assigned by the application via the mapper. The database computes it from `quantity` and `unit_price`.

Actual SQL may differ in quoting, column order, and how generated keys are retrieved. The goal to verify is that the read-only column does not appear in a value-assignment position in the write statement.

### 7.4. Why Is Reloading Needed?

Do not assume `save` automatically refreshes all database-generated properties. The framework updating the generated ID on the object does not prove that other computed columns were reloaded as well.

In the example:

- Before saving, the object holds `lineTotal = 999.00`.
- The database may now hold a total of `100.00`.
- If the write path does not reload this column, the object returned from `save` may still fail to reflect the database value.
- An explicit `findById` call reads back the authoritative value.

When designing a service, decide whether the response needs the value from the in-memory object or the latest value from the database. If reloading is required, factor in the extra query cost and consistency needs within an appropriate transaction.

Do not use `@ReadOnlyProperty` as a substitute for specialized generated-value retrieval mechanisms that your version or store may provide.

## 8. The Store Decides Which Operations the Annotations Affect

### 8.1. JDBC and R2DBC: Inspecting Written and Selected Columns

In relational mapping paths that support the annotation, a typical use case for `@ReadOnlyProperty` is reading database-managed columns while excluding them from mapper-generated write operations.

However, verify separately:

- `INSERT` and `UPDATE` generated by repositories or templates.
- Whether custom queries and projections return that column.
- How generated values are retrieved after writing.
- Custom converters or callbacks in the application.

If a custom query selects only `id`, `quantity`, and `unit_price`, do not expect the mapper to magically have `line_total` to assign. The impact of missing columns also depends on result types and how objects are instantiated.

R2DBC uses a reactive execution model. Two modules sharing an annotation does not turn a blocking JDBC example into an R2DBC example that can be copied verbatim.

### 8.2. MongoDB: Omitting a Field on Write Differs from Preserving It in the Document

A mapping converter supporting `@ReadOnlyProperty` can omit the property from the document generated from the object. The next critical question is how the save operation uses that document.

Suppose the current document is:

```json
{
  "_id": "p-1",
  "name": "Notebook",
  "externalScore": 87
}
```

The model maps `externalScore` as read-only. The document prepared for writing may retain only:

```json
{
  "_id": "p-1",
  "name": "Notebook Pro"
}
```

If the final operation **replaces the entire document**, a field absent from the replacement document can be lost from the stored record. If the operation only updates `name` via a selective update, `externalScore` can be preserved.

Therefore:

```text
Omitting a field from the write document
    ≠
Guaranteeing the old field in the database is preserved
```

For business requirements that protect fields managed by an external system, check explicitly whether the repository/template uses replacement or selective update. Do not apply inferences from JDBC `UPDATE` to every document `save` operation.

### 8.3. JPA: Provider Manages Entity Mapping

Spring Data JPA uses the JPA provider to manage most entity mapping and the persistence context.

For JPA entities, use the provider's mapping mechanisms, such as:

- `jakarta.persistence.Access` to choose field access or property access in a Jakarta Persistence environment.
- `jakarta.persistence.Column(insertable = false, updatable = false)` when configuring a column not to be written.
- Provider-appropriate generated value or refresh mechanisms to read database-generated values.

Applications on older JPA lines may use the `javax.persistence` namespace; follow your actual dependencies.

Do not replace JPA's `@Access` with Commons' `@AccessType` and assume Hibernate or another provider will alter its entity access strategy. Similarly, do not treat `@ReadOnlyProperty` as an equivalent guarantee to JPA column configuration.

Also avoid confusing `org.springframework.data.annotation.Transient` with JPA's transient annotation when configuring provider-managed entities.

### 8.4. Other Stores and Execution Paths

For Cassandra, Redis, Elasticsearch, or other modules, check the mapping implementation of your specific module and version. The key questions remain the same:

1. Does the converter use this Commons metadata?
2. Do both read and write paths go through that same converter?
3. Is the write operation a partial update, upsert, or replacement?
4. Is an omitted field kept intact, defaulted, or deleted by the store?
5. Do custom queries, bulk operations, or native clients go through the same mapping mechanism?

The name `save` on a repository is an operation abstraction; it does not fully describe the underlying statement or execution protocol across all stores.

## 9. Do Not Overgeneralize to CRUD, Derived Queries, Projections, and Auditing

### 9.1. CRUD and Custom Writes

A read-only property can still be persistent metadata for the load direction. That does not mean every write path is forbidden from modifying it.

For example, a hand-written SQL statement:

```sql
UPDATE some_table
SET externally_managed_value = ?
WHERE id = ?;
```

is not disabled simply because the Java entity marks the corresponding field with `@ReadOnlyProperty`. The database may reject it due to its own constraints, but that is a different execution layer.

Apply the same principle to native clients or manually constructed update commands: identify which parts pass through the mapping converter and which parts are specified directly by code.

### 9.2. Derived Queries

`@AccessType` does not change the property name seen by the method-name parser. It also does not turn `findBySku` into a query against a different column name on its own.

`@ReadOnlyProperty` does not mean the property is forbidden in search conditions. Queryability still depends on the property, mapped name, data type, and store capabilities.

The annotation does not create an index, does not make queries on generated columns faster, and does not add support for an operator the store lacks.

### 9.3. Projections

A projection may select only a subset of data. A read-only property can only receive a value if the query result data and mapping path supply that value.

For example, a projection containing only `id` and `quantity` does not become a projection with `lineTotal` due to an annotation on the root entity.

Also distinguish an interface projection backed by query result data from a fully loaded entity. Do not use a projection getter returning a value as proof that the entity's setter executed.

### 9.4. Auditing

Auditing annotations such as `@CreatedDate` or `@LastModifiedDate` describe metadata for the auditing infrastructure when enabled and supported by the module.

If application-side auditing assigns a timestamp to the object while the same property is excluded from writes by `@ReadOnlyProperty`, the newly assigned value may not be saved by the mapper.

Choose the source of truth explicitly:

- Application auditing assigns it and the mapper writes it to the store.
- Database or another system manages it, and the application reads it back.
- A coordinated design with explicit, verifiable rules.

Do not stack annotations and expect the framework to infer business precedence between update sources.

## 10. Inspect Metadata First, Verify Actual Operations Second

When diagnosing issues, you can inspect `PersistentEntity` and `PersistentProperty` provided by the store's mapping context.

Helper example using Commons abstractions:

```java
import org.springframework.data.mapping.PersistentEntity;
import org.springframework.data.mapping.PersistentProperty;

public final class MappingMetadataPrinter {

    private MappingMetadataPrinter() {
    }

    public static <T, P extends PersistentProperty<P>> void printProperty(
            PersistentEntity<T, P> entity,
            String propertyName) {

        P property = entity.getPersistentProperty(propertyName);

        if (property == null) {
            throw new IllegalArgumentException(
                    "No mapped property: " + propertyName);
        }

        System.out.println(
                "usePropertyAccess=" + property.usePropertyAccess());
        System.out.println(
                "isWritable=" + property.isWritable());
        System.out.println(
                "isTransient=" + property.isTransient());
    }
}
```

The `entity` input must come from the mapping context actually used by the converter or store module. Do not create an arbitrary context and use its results to draw conclusions about another mapper in the application.

With expected metadata for `lineTotal` in the JDBC example:

```text
usePropertyAccess=false
isWritable=false
isTransient=false
```

The output helps explain how the framework views the property. However, accurate metadata does not yet prove the SQL statement, document replacement, or custom query behaves as desired.

You must also observe converter output, executed statements, or data read back from the store. In particular, `isWritable=false` does not mean the database account lacks permission to write that column.

## 11. Meaningful Verification Scenarios

### 11.1. Verifying Field Access vs. Property Access

Use an intentionally unnormalized store value, such as `" ab-10 "`.

With a mutable model and a no-arg constructor:

1. Load under field-access configuration, recording the value inside the object.
2. Switch the property to property access with a normalizing setter.
3. Reload the same data and compare.
4. Save the object and observe the value actually sent to the store.

The verification must confirm whether the mapper passes through the setter. Calling `setSku` directly from a test and checking the result does not verify the mapping path.

Do not use a counter not excluded from mapping to count setter invocations inside the entity, as that counter itself could become a persistent property. If you need to measure calls, choose an observation technique that does not alter the data model.

### 11.2. Verifying Read-Only with a Generated Column

On the `invoice_line` table:

1. Create an object with quantity `4`, unit price `25.00`, and fake line total `999.00`.
2. Call `save`.
3. Confirm the write statement does not assign `line_total`.
4. Read back and verify line total equals numeric value `100.00`.
5. Change quantity to `5`, keep unit price, save, and read back.
6. Verify line total equals numeric value `125.00`.
7. Distinguish the object state immediately after `save` from the object state after reload.

When comparing `BigDecimal`, watch out for scale if the check needs numeric-value comparison. `100.0` and `100.00` can differ under `equals` despite being numerically equivalent.

### 11.3. Verifying Field Preservation in a Document Store

Prepare a document containing a field managed by an external system:

1. Read the document into an object.
2. Modify a field the application is permitted to manage.
3. Save through the exact API the application intends to use.
4. Read the raw document from the store.
5. Verify the external field still exists and remains unchanged.
6. Compare against a selective update path if the previous operation used replacement.

This scenario tests the business requirement of "preserving the field," rather than merely verifying "the converter omits the field from the document."

## 12. Common Errors and Troubleshooting Direction

| Symptom | Possibility to Examine | Resolution Direction |
| --- | --- | --- |
| Setter does not run when loading entity | Field access or constructor mapping | Check access type and object creation strategy |
| Value trimmed or uppercased after load-then-save | Setter/getter in property access transforms data | Separate business transformation from accessors or confirm it is intentional |
| Read-only field always `null` on load | Query omits data, wrong column name, or missing population path | Check query result, metadata, and constructor/accessors |
| Database-generated value absent right after `save` | Write path did not reload generated property | Reload explicitly or use store-supported generated-value retrieval |
| Database rejects assigning generated column | Property not excluded from actual write path | Check annotation import, mapper, and write statement |
| Added Commons annotation yet JPA entity unchanged | JPA provider uses its own mapping mechanism | Use corresponding JPA configuration and verify provider |
| Document loses read-only field after save | Document replacement omits field from replacement data | Choose an update path matching field-preservation requirements |
| Auditing updates object yet data is not saved | Property excluded from write direction | Reconcile source of truth and property mapping |
| Final field still appears in written data | `final` does not mean read-only mapping | Use metadata matching the goal and store |
| Custom update still modifies read-only field | Hand-written write path is not fully constrained by annotations | Adjust custom writes and store constraints per business rules |

When investigating, always note the Commons version, store module, entity type, and operation API invoked. Do not elevate an annotation into a system-wide guarantee after checking only one converter.

## 13. Comprehensive Practice Exercise

Design a product model containing:

- `sku`: decide whether to normalize on load.
- `unitPrice`: managed by the application.
- `lastCalculatedAt`: managed by the database or an external system.
- A display-only, non-persistent property.

Execute:

1. Choose a store and describe the actual read–write paths.
2. Decide between field access or property access for `sku`, explaining the impact on historical data.
3. Map the store-managed property using a mechanism supported by the module.
4. Exclude the display property from normal mapping.
5. Prove data from the store loads into the right property.
6. Prove write operations do not send an application-assigned value for the read-only property.
7. Separately verify whether old values are preserved in the store.
8. Determine whether reloading after write is needed to return an accurate response.

The result is complete when you can explain all three layers: what Commons metadata describes, what the store's mapper executes, and what the database or storage system ultimately guarantees.

`@AccessType` selects how the mapper accesses objects. `@ReadOnlyProperty` describes a property that is loaded yet excluded from writes in mapping implementations supporting the annotation. Final behavior must be evaluated across constructors/accessors, converters, and the store's specific operations.
