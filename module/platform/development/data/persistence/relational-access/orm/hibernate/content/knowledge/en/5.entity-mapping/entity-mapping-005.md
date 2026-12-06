# Non-Persisted Attributes Using @Transient and Java's transient Keyword

In Hibernate/JPA, an entity may contain fields used for presentation, temporary calculations, caching, or business processing that **do not need to be saved to the table**. Two similar-looking approaches are the `@Transient` annotation and Java's `transient` keyword:

~~~java
@Transient
private String displayLabel;

private transient String workingNote;
~~~

In entities mapped by field, both fields above are generally not written by the ORM to the database. However, **the original meanings of the two approaches differ**: `@Transient` controls JPA mapping, whereas `transient` is a Java language keyword controlling Java object serialization. The difference becomes critical when an entity uses property access, when passing objects through serialization, or when combining Hibernate with JSON APIs.

This lesson explains how to choose the right one, common sources of confusion, and how to observe their behavior through examples.

## 1. First: "Not Saved" Where?

A Java object can pass through several independent mechanisms:

1. **ORM persistence:** Hibernate/JPA maps entity attributes to database columns or associations.
2. **Java object serialization:** `ObjectOutputStream` writes object state into a byte stream if the class supports `Serializable`.
3. **JSON serialization:** Jackson or another library converts objects to JSON for an API.
4. **Java memory:** an object lives on the heap, including fields serving only runtime calculations.

`@Transient` and `transient` affect these mechanisms differently. A field not persisted by Hibernate to a table can still remain in memory, appear in JSON, or be written to a byte stream by Java serialization.

### 1.1. `@Transient` Belongs to Jakarta Persistence

With modern Jakarta Persistence:

~~~java
import jakarta.persistence.Transient;
~~~

In legacy JPA projects using the Java EE namespace:

~~~java
import javax.persistence.Transient;
~~~

The two imports serve different API generations; use the namespace matching the running framework version. Do not mix both annotation types in the same entity model.

This annotation tells JPA that **the marked attribute is not a persistent attribute**. Under the corresponding access mode, Hibernate excludes that attribute from the entity mapping model:

- Does not create a column mapping for that attribute.
- Does not read/write its value when loading, inserting, or updating the entity.
- Does not dirty-check changes to that attribute alone to generate SQL updates.
- Does not treat that attribute as a persistent path usable in JPQL/Criteria.

`@Transient` does not delete an existing column from the database and does not clear values currently held in the Java object.

### 1.2. `transient` Is a Java Keyword

`transient` is written directly in the field declaration, like `private` or `final`:

~~~java
private transient String temporaryToken;
~~~

It instructs **default Java serialization** not to write the field into the stream when the object is serialized using `ObjectOutputStream`. It is not a JPA annotation and requires no `import`.

In an entity using **field access**, JPA also skips fields with the Java `transient` modifier by default. However, if the entity uses **property access**, annotations on the getter determine attribute mapping; a `transient` Java backing field does not necessarily cause the corresponding getter to be skipped.

Therefore, the rule "`transient` is always equivalent to `@Transient` in JPA" is inaccurate across all access modes.

## 2. Basic Example with a Hibernate Entity

Suppose table `employees` stores `id`, `first_name`, `last_name`, and `department`:

~~~java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Transient;

@Entity
@Table(name = "employees")
public class Employee {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "first_name", nullable = false)
    private String firstName;

    @Column(name = "last_name", nullable = false)
    private String lastName;

    private String department;

    @Transient
    private String displayLabel;

    private transient String importBatchMarker;

    protected Employee() {
        // Constructor for JPA to instantiate the entity.
    }

    public Employee(String firstName, String lastName, String department) {
        this.firstName = firstName;
        this.lastName = lastName;
        this.department = department;
    }

    public String getFullName() {
        return firstName + " " + lastName;
    }

    public void setDisplayLabel(String displayLabel) {
        this.displayLabel = displayLabel;
    }

    public String getDisplayLabel() {
        return displayLabel;
    }

    public void setImportBatchMarker(String marker) {
        this.importBatchMarker = marker;
    }

    public String getImportBatchMarker() {
        return importBatchMarker;
    }
}
~~~

In this example, `@Id` is placed on a **field**, so JPA defaults to **field access** for the entity (discussed in detail later).

When Hibernate maps the entity:

| Attribute | Saved by ORM? | Reason |
| --- | --- | --- |
| `id` | Yes | Persistent primary key |
| `firstName` | Yes | Persistent field mapped to column `first_name` |
| `lastName` | Yes | Persistent field mapped to column `last_name` |
| `department` | Yes | Ordinary persistent field |
| `displayLabel` | No | Has `@Transient` on the field |
| `importBatchMarker` | No | Field has the Java `transient` modifier under field access |
| `getFullName()` | Does not create an extra column | Under field access, this computed getter does not automatically become a persistent property |

`displayLabel` suits a UI label temporarily assigned by the application. `importBatchMarker` may hold data for an import batch. Both values remain usable on the current Java object, yet **are not restored from the table when querying the entity again**.

Usage example:

~~~java
Employee employee = new Employee("Lan", "Nguyen", "Sales");
employee.setDisplayLabel("New employee");
employee.setImportBatchMarker("batch-2026-11");

// Assume em is participating in a valid transaction:
em.persist(employee);
em.flush();

Long id = employee.getId();
em.clear(); // Detach managed entities so the next read reloads from DB.

Employee reloaded = em.find(Employee.class, id);

System.out.println(reloaded.getFullName());          // Lan Nguyen
System.out.println(reloaded.getDisplayLabel());      // null
System.out.println(reloaded.getImportBatchMarker()); // null
~~~

This snippet assumes the temporary fields **have no default initializers** and are not set by another callback. If an initializer or `@PostLoad` is added for those fields, the new object can receive a non-`null` value, but it still is not data read by Hibernate from a corresponding column.

## 3. Comparison Table: @Transient vs. transient

The table below assumes the entity uses **field access** and the object is serialized by default Java serialization if `Serializable` is implemented.

| Aspect | JPA `@Transient` | Java `transient` |
| --- | --- | --- |
| Syntax | Annotation placed on field/getter | Modifier placed on field |
| Origin | Jakarta Persistence/JPA | Java language |
| Primary purpose | Excludes attribute from ORM persistence | Excludes field from default Java serialization |
| Usable on getters? | Yes, when getters are the appropriate mapping site | No; `transient` applies only to fields |
| Usable on fields? | Yes | Yes |
| In JPA field access | Not mapped | Not mapped under persistent field rules |
| In JPA property access | Excludes getter from mapping if placed on getter | Modifier on backing field **does not automatically exclude** property getter |
| In default Java serialization | Does not cause Java to skip field | Java skips that field |
| Effect on JSON | Not a universal JSON rule | Depends on library/configuration and property discovery |
| Value exists in RAM? | Yes | Yes |

From this table, you can derive how to choose:

- If the goal is **not to persist an attribute with JPA/Hibernate**, use `@Transient` at the location matching the access strategy.
- If the goal is **not to serialize a field with Java Object Serialization**, use the `transient` keyword.
- If both behaviors are explicitly needed, both can be used on the same field when appropriate, but first understand the entity's access strategy.

Example:

~~~java
@Transient
private transient String inMemoryOnly;
~~~

This clearly states both intents in a field-access entity: do not persist via JPA and do not serialize the field via default Java serialization. It does not by itself determine whether the field appears in JSON.

## 4. Field Access and Property Access Determine Where to Place @Transient

This is the most important part when applying `@Transient`. JPA supports two ways to access entity state:

- **Field access:** the provider reads/writes fields directly; mapping annotations are primarily placed on fields.
- **Property access:** the provider reads/writes via JavaBeans getters/setters; mapping annotations are primarily placed on getters.

By default rules, the placement of `@Id` or `@EmbeddedId` generally determines the entity's access strategy, unless `@Access` is explicitly configured. Keep one consistent strategy within an entity, or only mix when `@Access` is properly declared.

### 4.1. Field Access: @Id on Field

~~~java
@Entity
public class Product {

    @Id
    private Long id;

    private String name;

    @Transient
    private String uiHint;

    private transient String importNote;

    // Getters/setters may exist for Java code,
    // but ORM maps by field.
}
~~~

Hibernate reads `name` from the field and skips `uiHint` and `importNote`. Placing `@Transient` on another getter in the same entity **does not automatically control a field mapping** while the entity uses field access.

For example, writing only:

~~~java
public class ProductViewExample {
    @Id
    private Long id;

    private String note;

    @Transient
    public String getNote() {
        return note;
    }
}
~~~

This snippet illustrates an annotation placement **you should not rely on**: if the entity uses field access because `@Id` is on a field, `@Transient` on `getNote()` is not the proper way to exclude the persistent field `note`. Place `@Transient` on the field itself in that case.

### 4.2. Property Access: @Id on Getter

~~~java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Transient;

@Entity
public class Product {

    private Long id;
    private String name;
    private transient String uiHint;

    @Id
    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    @Transient
    public String getUiHint() {
        return uiHint;
    }

    public void setUiHint(String uiHint) {
        this.uiHint = uiHint;
    }
}
~~~

Here JPA uses **property access** because `@Id` is on `getId()`. Getter `getUiHint()` is a JavaBeans property and must be **excluded from JPA with `@Transient` on the getter**. The `transient` modifier on the `uiHint` field itself only governs Java serialization behavior and is not a reliable way to exclude this getter from JPA mapping.

When using property access, a computed getter such as:

~~~java
public String getDisplayName() {
    return getName() + " (on sale)";
}
~~~

should also be marked `@Transient` if it is not a persistent property. Having only a computed getter or lacking a setter can cause the provider to consider the property invalid or attempt to map it according to JavaBeans rules; marking intent explicitly prevents confusion.

### 4.3. Mixing Access Strategies with @Access

There are special cases where you want most attributes mapped by field but one attribute mapped via getter. JPA supports `@Access(AccessType.FIELD)` and `@Access(AccessType.PROPERTY)` at the class or attribute level.

~~~java
@Entity
@Access(AccessType.FIELD)
public class Article {

    @Id
    private Long id;

    private String title;

    @Transient
    private String displayTitle;

    @Access(AccessType.PROPERTY)
    @Column(name = "normalized_title")
    public String getNormalizedTitle() {
        return title == null ? null : title.trim().toLowerCase();
    }

    public void setNormalizedTitle(String value) {
        // Setter/field must be designed to match the persistence contract.
    }
}
~~~

This merely illustrates the access-selection capability; mapping a computed value whose getter computes dynamically while the setter holds no state must be designed carefully to avoid load errors. In business code, the simpler approach is usually to **choose one access strategy consistently**, keep computed attributes `@Transient`, or persist a dedicated field with clear getter/setter methods if persistence is genuinely desired.

## 5. Java Serialization: @Transient Does Not Mean Java transient

A Java object is only serialized by the traditional mechanism if it satisfies the `java.io.Serializable` contract (or another applicable serialization mechanism). When using default Java serialization:

~~~java
import jakarta.persistence.Transient;
import java.io.Serializable;

public class ReportState implements Serializable {

    private static final long serialVersionUID = 1L;

    private String savedValue = "A";

    @Transient
    private String jpaIgnored = "B";

    private transient String javaIgnored = "C";

    public String getSavedValue() {
        return savedValue;
    }

    public String getJpaIgnored() {
        return jpaIgnored;
    }

    public String getJavaIgnored() {
        return javaIgnored;
    }
}
~~~

Suppose the object is written with `ObjectOutputStream` and read back with `ObjectInputStream` using default mechanics:

- `savedValue` is written to the stream, so it is normally restored as `"A"`.
- `jpaIgnored` **is still written**, because `@Transient` does not govern Java serialization, so it is normally restored as `"B"`.
- `javaIgnored` is omitted from the stream because of the `transient` modifier; after default deserialization, the field receives its default value `null`, unless custom logic behaves otherwise.

This is an example of Java object serialization, not Hibernate SQL. This class does not even need to be a JPA entity to demonstrate the difference.

**Security note:** Do not treat `@Transient` as a measure to protect secret data from all forms of transmission. It only governs ORM mapping. Even Java `transient` only affects one specific serialization mechanism; the system still needs clear boundaries for storage, logging, and data transmission.

## 6. What Is the Lifecycle of a @Transient Attribute?

When you assign a value to a `@Transient` field, it is still an ordinary Java assignment. Hibernate keeps no persistent copy of this field in the database.

Example:

~~~java
Order order = em.find(Order.class, orderId);

// Assume Order has a @Transient field named screenMessage.
order.setScreenMessage("Today's offer");

em.flush(); // Does not cause screenMessage to appear in the DB.

System.out.println(order.getScreenMessage()); // Value still exists on the object.
~~~

Three actions must be distinguished:

1. **Flush:** synchronizes persistent changes to the database; transient values are excluded from SQL.
2. **Clear/detach:** the entity is no longer managed, yet the referenced Java object still retains its transient fields. `clear()` does not wipe fields on the existing object.
3. **Reloading into a new object:** Hibernate only reads persistent attributes; transient values are initialized by constructors/initializers/callbacks if present, not from a database column.

Changing a `@Transient` field alone does not create ORM dirty state for that field. If the entity also has persistent changes, persistent columns are updated normally upon flush; transient values are not piggybacked into SQL just because another `UPDATE` occurred.

### 6.1. Derived Values: Prefer Computed Getters When Simple

If an attribute is simply derived from stored fields, a cached field is not necessarily required:

~~~java
@Entity
public class Person {

    @Id
    private Long id;

    private String firstName;
    private String lastName;

    @Transient
    public String getFullName() {
        return firstName + " " + lastName;
    }
}
~~~

The snippet above assumes **field access** because `@Id` is on a field. Under field access, getters are already not mapped automatically; `@Transient` on the getter here expresses intent to human readers rather than being the annotation governing mapping. To stay consistent with field access, the simpler style is to leave the getter unannotated:

~~~java
public String getFullName() {
    return firstName + " " + lastName;
}
~~~

Placing `@Transient` on the getter is **necessary under property access** when that getter must not be persisted. Computing the value at call time avoids stale temporary data when `firstName` or `lastName` changes.

### 6.2. Using @Transient to Hold an In-Entity Cache

If a computation is expensive and you want to cache it, you can declare a field:

~~~java
@Transient
private BigDecimal cachedTotal;
~~~

One issue to handle: when source fields such as `quantity` or `unitPrice` change, `cachedTotal` **is not automatically updated or invalidated by Hibernate**. You must clear/recompute the cache yourself or use a pure computation method to eliminate stateful caching.

If you only need to initialize a value after JPA loads the entity, you can use the `@PostLoad` lifecycle callback:

~~~java
@Transient
private String displayText;

@PostLoad
private void afterLoad() {
    displayText = code + " - " + name;
}
~~~

`@PostLoad` runs after the entity is loaded per the JPA lifecycle, helping recompute display information. However, this callback **does not run automatically every time source attributes are modified via setters**, so you must actively update the value or compute it directly when reading.

## 7. @Transient vs. Easily Confused Tools

### 7.1. @Transient Differs from @Column(insertable = false, updatable = false)

Example:

~~~java
@Column(name = "created_at", insertable = false, updatable = false)
private LocalDateTime createdAt;
~~~

The `createdAt` attribute **is still mapped and read from the database**. The two flags `insertable = false` and `updatable = false` only exclude the column from SQL INSERT/UPDATE statements generated by Hibernate for that attribute; they do not remove the attribute from the persistence model. This style can suit columns managed by database defaults or triggers, depending on schema configuration.

By contrast:

~~~java
@Transient
private LocalDateTime lastDisplayedAt;
~~~

`lastDisplayedAt` has no persistent mapping; Hibernate does not automatically read it from any column.

### 7.2. @Transient Differs from Hibernate's @Formula

`@Formula` is a Hibernate-specific extension that uses a SQL expression to map a computed attribute when reading data:

~~~java
@Formula("unit_price * quantity")
private BigDecimal lineTotal;
~~~

If the corresponding columns/data types exist and the expression is valid for the database, Hibernate can fetch `lineTotal` as a SQL result without requiring a physical `line_total` column. This is still a **mapped value read from the database**, unlike `@Transient` which exists only in Java memory.

`@Formula` depends on Hibernate and appropriate SQL syntax; it is not a standard JPA annotation. Consider portability and generated queries.

### 7.3. @Transient Differs from @JsonIgnore and @JsonProperty

Example with Jackson:

~~~java
@Entity
public class Account {

    @Id
    private Long id;

    private String email;

    @Transient
    private String oneTimeDisplayMessage;

    @JsonIgnore
    private String internalComment;
}
~~~

`@Transient` excludes `oneTimeDisplayMessage` from JPA persistence; it is **not a general JSON rule**. `@JsonIgnore` tells Jackson to skip `internalComment` during JSON mapping under standard configuration; this **does not cause JPA to skip that field from the database**.

An attribute can simultaneously be:

- Not saved in the database yet included in the JSON response if the serializer permits.
- Saved in the database yet excluded from the JSON API.
- Excluded from both the database and JSON when both mechanisms are configured independently.

In real APIs, using DTOs to decouple JSON contracts from entities usually gives better control over returned data. In particular, do not rely on `@Transient` to hide sensitive data from an API.

### 7.4. JPA @Transient vs. Same-Named Annotations in Other Frameworks

Some libraries provide their own `Transient` annotation for their data models, such as `org.springframework.data.annotation.Transient` in Spring Data. For entities managed by JPA/Hibernate, make sure to import and place the exact `jakarta.persistence.Transient` (or `javax.persistence.Transient` for legacy JPA projects).

Similarly, annotations for JSON handling, validation, or schema migration do not automatically change ORM persistence decisions unless an integration framework specifies otherwise.

## 8. When Should @Transient Be Used in Applications?

### 8.1. Presentation-Only Values

For example, a `Product` entity has `price` and `discountPercent` columns, while the UI needs a label:

~~~java
@Transient
private String priceBadge;
~~~

The application can assign `"20% Off"` depending on user or campaign context. If the value is only used for API responses, a DTO may be an even better place than the entity.

### 8.2. Derived Results Computed from Stored Fields

Example:

~~~java
public BigDecimal getEstimatedTotal() {
    return unitPrice.multiply(BigDecimal.valueOf(quantity));
}
~~~

If computed directly from `unitPrice` and `quantity`, no extra column is needed. When the entity uses property access, mark the getter `@Transient` so it is not mapped.

If the result needs to be queried, sorted, or filtered on the database side with JPQL, a Java-only transient property is not enough. You may need a JPQL expression, projection, generated column, or another suitable mapping.

### 8.3. Intermediate Data for Import/Export

An entity can hold a temporary message about a row being processed, in-RAM computation state, or a batch marker. If it does not need to survive past the transaction, placing `@Transient` fits JPA; if you also want Java serialization to exclude it from streams, consider the `transient` modifier.

Do not use an entity as a long-lived job-state store simply because it has `@Transient` fields: that state will be lost when the application restarts, instances change, or the entity is reloaded.

### 8.4. Runtime Dependencies or Resources

Do not directly map objects like `ExecutorService`, network clients, or cache services to SQL columns. Also consider **not holding infrastructure resources inside entities at all**; services are a more appropriate home for complex dependencies. If a runtime field must live on the object, exclude it from persistence and manage its lifecycle, serialization, and thread safety.

## 9. Situations Where @Transient Should Not Be Overused

### 9.1. When Filtering/Sorting in JPQL Is Needed

JPQL operates on **persistent attributes** of entities. If `fullName` is only a `@Transient` Java property, the query:

~~~java
em.createQuery(
    "SELECT p FROM Person p ORDER BY p.fullName",
    Person.class);
~~~

is invalid simply because the object has a `getFullName()` getter. To sort by full name, use an expression based on mapped fields, a persisted column, or database-appropriate native SQL.

### 9.2. When the Attribute Must Survive Reloading

If business rules require an "approval note" to remain intact after an application restart, it must be saved in the database or an appropriate store. `@Transient` is unsuitable because it specifically excludes the value from ORM persistence.

### 9.3. When You Want a Read-Only Field Still Fetched from the Database

`@Transient` prevents Hibernate from reading that field from the database. If the goal is "column exists in the DB, but the application does not write it," consider an appropriate read-only mapping such as `@Column(insertable = false, updatable = false)` or another mapping depending on the case.

### 9.4. When Trying to Secure Data or Control JSON

If the goal is to avoid sending emails, phone numbers, tokens, or internal information over an API, define explicit API/DTO contracts, authorization, and JSON serialization rules. `@Transient` only handles JPA storage; it is not a general protection mechanism for sensitive information.

### 9.5. When an Association Actually Needs to Be Persisted

If an entity has a `@ManyToOne`, `@OneToMany`, or `@ElementCollection` attribute that must be saved, putting `@Transient` on it removes it from the ORM model according to the access strategy. Do not do that merely to avoid slow queries; solve it properly via fetch strategies, projections, or relationship design.

## 10. End-to-End Example: Non-Persisted Attributes Across a Transaction

Suppose we have an entity:

~~~java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Transient;

@Entity
public class Customer {

    @Id
    private Long id;

    private String name;

    @Transient
    private String displayMessage;

    private transient String processingTag;

    protected Customer() {}

    public Customer(Long id, String name) {
        this.id = id;
        this.name = name;
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public void setDisplayMessage(String value) {
        displayMessage = value;
    }

    public String getDisplayMessage() {
        return displayMessage;
    }

    public void setProcessingTag(String value) {
        processingTag = value;
    }

    public String getProcessingTag() {
        return processingTag;
    }
}
~~~

The system uses `FIELD` access because `@Id` is on a field. Assume table `customer` has a matching schema and a transaction is open:

~~~java
Customer customer = new Customer(101L, "Minh");
customer.setDisplayMessage("Loyal customer");
customer.setProcessingTag("import-001");

em.persist(customer);
em.flush();

System.out.println(customer.getDisplayMessage());
// Loyal customer: Java object is still alive in RAM.

em.clear();

Customer fromDatabase = em.find(Customer.class, 101L);
System.out.println(fromDatabase.getName());           // Minh
System.out.println(fromDatabase.getDisplayMessage()); // null
System.out.println(fromDatabase.getProcessingTag());  // null
~~~

Because the two fields are non-persistent, Hibernate only saves the values corresponding to `id` and `name`. They cannot be queried back from the database via `em.find()` alone.

In a real application, the transaction must commit or roll back properly and IDs must not collide. To demonstrate the effect clearly, calling `em.clear()` prevents `em.find()` from simply returning the already-managed object whose transient fields still remain in RAM.

### 10.1. How to Observe via an Integration Test

An integration test against a real database or compatible test database can:

1. Create a new entity and assign values to persistent fields as well as both transient fields.
2. Call `persist()` and `flush()` inside a transaction.
3. Call `clear()` to clear the persistence context.
4. Use `find()` to load a fresh object from the database.
5. Assert that persistent values remain, while transient values are not restored from columns.
6. If the entity has initializers or callbacks, distinguish values set by Java itself from values read from the database.

In addition to testing a field-access entity, include a property-access case with `@Id` on the getter and `@Transient` on the getter to be excluded, as this is where annotations and Java modifiers are most easily confused.

## 11. Common Misconceptions

| Claim | Truth to remember |
| --- | --- |
| "`@Transient` and `transient` are interchangeable in every entity." | They have different meanings; property access can cause JPA handling to differ. |
| "Having `@Transient` means Java will not serialize the field." | Default Java serialization does not skip a field solely because of JPA `@Transient`. |
| "Having `transient` is enough to exclude an attribute even when JPA uses getters." | With property access, mapping must be handled on the getter, usually via `@Transient` on the getter. |
| "Flush clears `@Transient` values from the object." | Flush only synchronizes persistent attributes; the current object still keeps values in RAM. |
| "Clear sets all transient fields to null." | Clear detaches objects; independent initialization is only observed when loading a new object. |
| "`@Transient` keeps a field out of JSON." | JSON serialization is governed by the JSON library and API contract. |
| "`@Transient` is the same as a read-only column." | A read-only column is still mapped/read; `@Transient` maps no column. |
| "If a getter exists, JPQL can always query the attribute." | Only persistent properties in the mapping can be referenced as JPQL paths. |
| "Changing a transient field generates an UPDATE." | Hibernate does not dirty-check it as persistent state. |
| "Placing `@Transient` anywhere takes effect." | Annotation placement must match FIELD or PROPERTY access. |

## 12. Quick Decision Rules

Ask these questions in order:

1. **Does the attribute need to be written to and read back from the database?** If yes, it must be mapped persistently in the appropriate way. Do not use `@Transient`.
2. **Is this a value used only in RAM, for display or calculation?** You can use `@Transient`, or move it to a DTO/service if it does not belong in the entity.
3. **Does the entity use field access or property access?** Determine via `@Id`/`@EmbeddedId` and `@Access` declarations. Place the annotation on the corresponding field or getter.
4. **Is Java `ObjectOutputStream` serialization used?** If the field must be excluded from the byte stream, use Java `transient` and review serialization rules.
5. **Is the entity returned over JSON?** Design a dedicated DTO or appropriate JSON annotations; do not assume `@Transient` controls JSON.
6. **Do you need to filter, sort, or update data with SQL/JPQL?** In that case, design a persistence mapping or projection instead of relying on a Java-only transient field.

## 13. Practice Exercises

### Exercise 1: Identify Persisted Fields

Given a field-access entity:

~~~java
@Entity
class Task {

    @Id
    private Long id;

    private String title;

    @Transient
    private String uiColor;

    private transient String localTrace;
}
~~~

Identify which fields are mapped by JPA, which fields will not exist in data read back from the database, and why the two non-persisted fields have different mechanics outside JPA.

### Exercise 2: Spot the Bug with Property Access

~~~java
@Entity
class Book {

    private Long id;
    private transient String previewText;

    @Id
    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getPreviewText() {
        return previewText;
    }

    public void setPreviewText(String text) {
        previewText = text;
    }
}
~~~

If `previewText` is strictly for display and must never be mapped, fix the mapping by placing `@Transient` in the proper position.

### Exercise 3: Comparing with Java Serialization

A class implementing `Serializable` has `@Transient String note` and `transient String cache`. Under default Java serialization, which field is omitted from the byte stream and why? What changes if the object is persisted via JPA field access?

### Exercise 4: Choosing a Design

A screen needs to display a "full name" based on first and last names. Compare a computed getter, a `@Transient` cache field, and a database column. In what scenario is a database column or query expression needed to support searching/sorting?

**Answer guidance:** Exercise 1 — `id` and `title` are persisted, while `uiColor` and `localTrace` are not; Exercise 2 — place `@Transient` on `getPreviewText()`; Exercise 3 — Java `transient` excludes `cache` from default serialization, whereas JPA `@Transient` alone does not exclude `note` from Java streams; Exercise 4 — a computed getter usually suffices for display, caching requires invalidation, and DB-side filtering/sorting requires an appropriate DB expression/mapping.

---

**Takeaway:** `@Transient` is an **ORM mapping** decision, whereas `transient` is a **Java serialization** decision. In a JPA entity, determine FIELD or PROPERTY access before choosing where to place the annotation. Then separate requirements for the database, object serialization, and JSON APIs; each mechanism has its own rules and lifecycle.
